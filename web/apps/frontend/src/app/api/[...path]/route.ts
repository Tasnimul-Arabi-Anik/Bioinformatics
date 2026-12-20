import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
const allowed = [
  "http://localhost:3100",
  "http://127.0.0.1:3100",
  process.env.BIOWEB_TAIL_ORIGIN,
].filter(Boolean);

async function proxy(req: NextRequest) {
  const origin = req.headers.get("origin");
  if (
    req.method === "POST" &&
    (!origin ||
      !allowed.includes(origin) ||
      req.headers.get("x-bioresearch") !== "1")
  )
    return new Response(null, { status: 403 });
  const path = req.nextUrl.pathname.slice(4);
  if (!/^\/[\w/-]+$/.test(path)) return new Response(null, { status: 404 });
  const headers = new Headers({ "x-br-proxy": "1", "x-bioresearch": "1" });
  const sid = req.cookies.get("br_session");
  if (sid) headers.set("cookie", "br_session=" + sid.value);
  if (origin) headers.set("origin", origin);
  if (req.headers.has("content-type"))
    headers.set("content-type", req.headers.get("content-type")!);
  if (
    req.method === "POST" &&
    (!req.headers.has("content-length") ||
      Number(req.headers.get("content-length")) > 33619968)
  )
    return Response.json({ detail: "Upload limit is 32 MiB" }, { status: 413 });
  const res = await fetch(
    "http://127.0.0.1:" +
      (process.env.BIOWEB_BACKEND_PORT || "8100") +
      path +
      req.nextUrl.search,
    {
      headers,
      method: req.method,
      body: req.method === "POST" ? await req.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
    },
  );
  const result = new Headers({ "cache-control": "private, no-store" });
  for (const k of ["content-type", "content-disposition", "set-cookie"]) {
    if (res.headers.has(k)) result.set(k, res.headers.get(k)!);
  }
  return new Response(res.body, { status: res.status, headers: result });
}
export { proxy as GET, proxy as POST };
