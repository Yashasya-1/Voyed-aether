"""TEST HARNESS ONLY — a small PostgREST-compatible shim over a real PostgreSQL/PostGIS database.

Purpose: run the API's Supabase Data API calls against the *real* migrations and RLS policies (Phase 3 security and
end-to-end tests) where the PostgREST binary cannot be used. Supports the subset the API uses:

  GET    /rest/v1/<rel>?select=a,b,embed(c)&col=op.value&or=(…)&order=c.desc&limit=&offset=
  POST   /rest/v1/<rel>            (insert / upsert with on_conflict + Prefer: resolution=merge-duplicates)
  PATCH  /rest/v1/<rel>?filters    DELETE /rest/v1/<rel>?filters
  POST   /rest/v1/rpc/<fn>         (named JSON arguments)

Requests run in their own transaction as role `authenticated` with `request.jwt.claim.sub` set from the bearer
token (so auth.uid() and every RLS policy apply), or as `service_role` (BYPASSRLS) for the service key — exactly the
Supabase contract. Identifiers are validated against a strict pattern; values are always bound parameters.
Never deploy this; it exists so security tests exercise the real database rules.
"""
from __future__ import annotations

import json
import re
from typing import Any

import jwt
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
ERRMAP = {"42501": 403, "23505": 409, "23503": 409, "23514": 400, "22023": 400, "22P02": 400, "P0001": 400, "23502": 400,
          "42703": 400, "42P01": 404, "42883": 404, "22007": 400, "22008": 400}


class ShimError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def ident(name: str) -> sql.Identifier:
    if not IDENT.match(name):
        raise ShimError(400, "PGRST100", f"invalid identifier {name!r}")
    return sql.Identifier(name)


class Shim:
    def __init__(self, dsn: str, service_key: str, jwt_secret: str | None = None):
        self.conn = psycopg.connect(dsn, autocommit=False)
        self.service_key = service_key
        self.jwt_secret = jwt_secret
        self._fk_cache: dict[tuple[str, str], tuple[str, str, str, str] | None] = {}
        self._types: dict[str, dict[str, str]] = {}

    def _coltypes(self, cur, table: str) -> dict[str, str]:
        if table not in self._types:
            cur.execute("reset role")
            cur.execute("select column_name, udt_name from information_schema.columns where table_schema = 'public' and table_name = %s", (table,))
            self._types[table] = dict(cur.fetchall())
        return self._types[table]

    def _adapt(self, types: dict[str, str], col: str, v):
        """JSON → column type like PostgREST: arrays for text[]/int[] columns, jsonb for json columns."""
        t = types.get(col, "")
        if isinstance(v, list) and t.startswith("_"):
            return v
        return Jsonb(v) if isinstance(v, (dict, list)) else v

    # ------------------------------------------------------------------ auth context
    def _auth(self, cur, token: str) -> None:
        if token == self.service_key:
            cur.execute("set local role service_role")
            return
        try:
            claims = jwt.decode(token, self.jwt_secret, algorithms=["HS256"], audience="authenticated") if self.jwt_secret \
                else jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError as exc:
            raise ShimError(401, "PGRST301", f"JWT invalid: {exc}") from None
        cur.execute("select set_config('request.jwt.claim.sub', %s, true), set_config('request.jwt.claims', %s, true)",
                    (claims["sub"], json.dumps(claims)))
        cur.execute("set local role authenticated")

    # ------------------------------------------------------------------ relationships for embedding
    def _relation(self, cur, base: str, other: str) -> tuple[str, str, str, str] | None:
        key = (base, other)
        if key in self._fk_cache:
            return self._fk_cache[key]
        q = """select kcu.table_name, kcu.column_name, ccu.table_name, ccu.column_name
               from information_schema.table_constraints tc
               join information_schema.key_column_usage kcu on tc.constraint_name = kcu.constraint_name and tc.table_schema = kcu.table_schema
               join information_schema.constraint_column_usage ccu on ccu.constraint_name = tc.constraint_name and ccu.table_schema = tc.table_schema
               where tc.constraint_type = 'FOREIGN KEY' and tc.table_schema = 'public'
                 and ((kcu.table_name = %s and ccu.table_name = %s) or (kcu.table_name = %s and ccu.table_name = %s)) limit 1"""
        cur.execute("reset role")
        cur.execute(q, (base, other, other, base))
        r = cur.fetchone()
        self._fk_cache[key] = r
        return r

    # ------------------------------------------------------------------ select list
    def _split_top(self, s: str, sep: str = ",") -> list[str]:
        out, depth, cur = [], 0, ""
        for ch in s:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == sep and depth == 0:
                out.append(cur)
                cur = ""
            else:
                cur += ch
        if cur:
            out.append(cur)
        return [x.strip() for x in out if x.strip()]

    def _select_list(self, cur, table: str, select: str, alias: str = "t") -> sql.Composable:
        parts: list[sql.Composable] = []
        for item in self._split_top(select or "*"):
            if item == "*":
                parts.append(sql.SQL("{}.*").format(sql.Identifier(alias)))
                continue
            m = re.fullmatch(r"([a-z_][a-z0-9_]*)\((.*)\)", item)
            if m:
                rel, inner = m.group(1), m.group(2)
                fk = self._relation(cur, table, rel)
                if not fk:
                    raise ShimError(400, "PGRST200", f"no relationship between {table} and {rel}")
                child_t, child_c, parent_t, parent_c = fk
                a2 = f"e_{rel}"
                cols = self._select_list(cur, rel, inner, a2)
                if child_t == table:   # many-to-one → object
                    q = sql.SQL("(select row_to_json(x) from (select {cols} from public.{rel} {a2} where {a2}.{pc} = {a}.{cc}) x) as {name}").format(
                        cols=cols, rel=ident(rel), a2=sql.Identifier(a2), pc=ident(parent_c), a=sql.Identifier(alias), cc=ident(child_c), name=ident(rel))
                else:                  # one-to-many → array
                    q = sql.SQL("(select coalesce(json_agg(x), '[]'::json) from (select {cols} from public.{rel} {a2} where {a2}.{cc} = {a}.{pc}) x) as {name}").format(
                        cols=cols, rel=ident(rel), a2=sql.Identifier(a2), cc=ident(child_c), a=sql.Identifier(alias), pc=ident(parent_c), name=ident(rel))
                parts.append(q)
            else:
                parts.append(sql.SQL("{}.{}").format(sql.Identifier(alias), ident(item)))
        return sql.SQL(", ").join(parts)

    # ------------------------------------------------------------------ filters
    def _cond(self, col: str, expr: str, alias: str = "t") -> tuple[sql.Composable, list]:
        neg = False
        if expr.startswith("not."):
            neg, expr = True, expr[4:]
        op, _, val = expr.partition(".")
        c = sql.SQL("{}.{}").format(sql.Identifier(alias), ident(col))
        ops = {"eq": "=", "neq": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
        if op in ops:
            cond, args = sql.SQL("{} " + ops[op] + " {}").format(c, sql.Placeholder()), [val]
        elif op in ("like", "ilike"):
            cond, args = sql.SQL("{}::text " + op + " {}").format(c, sql.Placeholder()), [val.replace("*", "%")]
        elif op == "in":
            vals = [v.strip().strip('"') for v in val.strip("()").split(",") if v.strip()]
            cond = sql.SQL("{}::text = any({})").format(c, sql.Placeholder())
            args = [vals]
        elif op == "is":
            if val not in ("null", "true", "false"):
                raise ShimError(400, "PGRST100", "is. supports null/true/false")
            cond, args = sql.SQL("{} is " + val).format(c), []
        else:
            raise ShimError(400, "PGRST100", f"unsupported operator {op}")
        return (sql.SQL("not ({})").format(cond) if neg else cond), args

    def _where(self, params: dict[str, str]) -> tuple[sql.Composable, list]:
        conds: list[sql.Composable] = []
        args: list = []
        for k, v in params.items():
            if k in ("select", "order", "limit", "offset", "on_conflict", "columns"):
                continue
            if k == "or":
                sub = []
                for part in self._split_top(v.strip("()")):
                    col, _, rest = part.partition(".")
                    cnd, a = self._cond(col, rest)
                    sub.append(cnd)
                    args += a
                conds.append(sql.SQL("({})").format(sql.SQL(" or ").join(sub)))
                continue
            cnd, a = self._cond(k, v)
            conds.append(cnd)
            args += a
        return (sql.SQL(" where ") + sql.SQL(" and ").join(conds)) if conds else sql.SQL(""), args

    def _order(self, order: str | None) -> sql.Composable:
        if not order:
            return sql.SQL("")
        parts = []
        for p in order.split(","):
            bits = p.strip().split(".")
            col = bits[0]
            d = "desc" if "desc" in bits[1:] else "asc"
            nulls = " nulls last" if "nullslast" in bits[1:] else ""
            parts.append(sql.SQL("t.{} " + d + nulls).format(ident(col)))
        return sql.SQL(" order by ") + sql.SQL(", ").join(parts)

    # ------------------------------------------------------------------ dispatch
    def handle(self, method: str, path: str, params: dict[str, str], headers: dict[str, str], body: bytes) -> tuple[int, Any]:
        token = (headers.get("authorization") or "").removeprefix("Bearer ").strip()
        prefer = headers.get("prefer", "")
        try:
            with self.conn.transaction(), self.conn.cursor() as cur:
                if path.startswith("/rest/v1/rpc/"):
                    return self._rpc(cur, token, path.rsplit("/", 1)[1], json.loads(body or b"{}"))
                table = path.removeprefix("/rest/v1/")
                ident(table)
                if method == "GET":
                    self._relation_prefetch(cur, table, params.get("select", "*"))
                    self._auth(cur, token)
                    return 200, self._select(cur, table, params)
                if method == "POST":
                    rows = json.loads(body or b"[]")
                    rows = rows if isinstance(rows, list) else [rows]
                    self._coltypes(cur, table)
                    self._auth(cur, token)
                    return 201, self._insert(cur, table, rows, params.get("on_conflict") if "merge-duplicates" in prefer else None)
                if method in ("PATCH", "DELETE"):
                    types = self._coltypes(cur, table)
                    self._auth(cur, token)
                    where, args = self._where(params)
                    if method == "PATCH":
                        upd = json.loads(body or b"{}")
                        sets = sql.SQL(", ").join(sql.SQL("{} = {}").format(ident(k), sql.Placeholder()) for k in upd)
                        q = sql.SQL("update public.{} t set {}{} returning to_json(t)").format(ident(table), sets, where)
                        cur.execute(q, [self._adapt(types, k, v) for k, v in upd.items()] + args)
                    else:
                        cur.execute(sql.SQL("delete from public.{} t{} returning to_json(t)").format(ident(table), where), args)
                    return 200, [r[0] for r in cur.fetchall()]
                raise ShimError(405, "PGRST", "method not allowed")
        except ShimError as e:            # the transaction context has already rolled back
            return e.status, {"code": e.code, "message": e.message}
        except psycopg.Error as e:
            code = e.sqlstate or "XX000"
            return ERRMAP.get(code, 400 if code.startswith("22") else 500), {"code": code, "message": str(e.diag.message_primary or e)}

    def _relation_prefetch(self, cur, table: str, select: str) -> None:
        for item in self._split_top(select):
            m = re.fullmatch(r"([a-z_][a-z0-9_]*)\((.*)\)", item)
            if m:
                self._relation(cur, table, m.group(1))

    @staticmethod
    def _val(v):
        return Jsonb(v) if isinstance(v, (dict, list)) else v

    def _select(self, cur, table: str, params: dict[str, str]) -> list:
        cols = self._select_list(cur, table, params.get("select", "*"))
        where, args = self._where(params)
        lim = sql.SQL(" limit {}").format(sql.Literal(int(params["limit"]))) if params.get("limit") else sql.SQL("")
        off = sql.SQL(" offset {}").format(sql.Literal(int(params["offset"]))) if params.get("offset") else sql.SQL("")
        q = sql.SQL("select to_json(r) from (select {} from public.{} t{}{}{}{}) r").format(cols, ident(table), where, self._order(params.get("order")), lim, off)
        cur.execute(q, args)
        return [r[0] for r in cur.fetchall()]

    def _insert(self, cur, table: str, rows: list[dict], on_conflict: str | None) -> list:
        out = []
        for row in rows:
            cols = list(row)
            q = sql.SQL("insert into public.{} ({}) values ({})").format(ident(table), sql.SQL(", ").join(ident(c) for c in cols),
                                                                       sql.SQL(", ").join(sql.Placeholder() for _ in cols))
            if on_conflict:
                keys = [k.strip() for k in on_conflict.split(",")]
                upd = [c for c in cols if c not in keys]
                q += sql.SQL(" on conflict ({}) do update set {}").format(
                    sql.SQL(", ").join(ident(k) for k in keys),
                    sql.SQL(", ").join(sql.SQL("{} = excluded.{}").format(ident(c), ident(c)) for c in upd) if upd else sql.SQL("{} = excluded.{}").format(ident(keys[0]), ident(keys[0])))
            q += sql.SQL(" returning to_json({}.*)").format(ident(table))
            cur.execute(q, [self._adapt(self._types.get(table, {}), c, row[c]) for c in cols])
            out.append(cur.fetchone()[0])
        return out

    def _rpc(self, cur, token: str, fn: str, args: dict) -> tuple[int, Any]:
        ident(fn)
        cur.execute("reset role")
        cur.execute("""select p.proretset, t.typname, p.proargnames,
                              array(select format_type(x, null) from unnest(p.proargtypes) x)
                       from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                       join pg_type t on t.oid = p.prorettype where n.nspname = 'public' and p.proname = %s limit 1""", (fn,))
        meta = cur.fetchone()
        if not meta:
            raise ShimError(404, "PGRST202", f"function {fn} not found")
        ptype = dict(zip(meta[2] or [], meta[3] or [], strict=False))
        self._auth(cur, token)
        named = sql.SQL(", ").join(sql.SQL("{} => {}").format(ident(k), sql.Placeholder()) for k in args)

        def conv(k, v):
            # As PostgREST: the argument's declared type decides. JSON null → SQL NULL; json/jsonb parameters get JSON;
            # array parameters (e.g. text[]) get SQL arrays.
            if v is None:
                return None
            t = ptype.get(k, "")
            if t in ("jsonb", "json") or isinstance(v, dict):
                return Jsonb(v)
            return v
        vals = [conv(k, v) for k, v in args.items()]
        if meta[0]:
            cur.execute(sql.SQL("select to_json(r) from public.{}({}) r").format(ident(fn), named), vals)
            return 200, [r[0] for r in cur.fetchall()]
        cur.execute(sql.SQL("select to_json(public.{}({}))").format(ident(fn), named), vals)
        return 200, cur.fetchone()[0]
