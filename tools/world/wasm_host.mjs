// Fait tourner le générateur WebAssembly sous Node, avec la même porte d'entrée que la page.
//   node tools/world/wasm_host.mjs moteur.wasm tables.json [graine] [visages] > world.json
import { readFileSync } from "node:fs";

export async function load(wasmPath) {
  const wasi = new Proxy({}, { get: () => () => 0 });
  const { instance } = await WebAssembly.instantiate(readFileSync(wasmPath), { wasi_snapshot_preview1: wasi });
  const x = instance.exports;
  x._initialize();
  const heap = () => new Uint8Array(x.memory.buffer);
  const text = (p) => { const h = heap(); let e = p; while (h[e]) e++; return new TextDecoder().decode(h.subarray(p, e)); };
  const begin = (tables, seed, faces = 0) => {
    const bytes = new TextEncoder().encode(tables);
    const p = x.aw_alloc(bytes.length);
    heap().set(bytes, p);
    const stages = x.aw_begin(p, bytes.length, Number(BigInt(seed) & 0xffffffffn), Number(BigInt(seed) >> 32n), faces);
    x.aw_free(p);
    if (!stages) throw new Error(text(x.aw_error()));
    return stages;
  };
  return { x, heap, text, begin };
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split("/").pop())) {
  const [wasm, tables, seed = "0", faces = "0"] = process.argv.slice(2);
  const w = await load(wasm);
  const stages = w.begin(readFileSync(tables, "utf8"), seed, Number(faces));
  for (let i = 0; i < stages; i++) w.x.aw_stage(i);
  process.stdout.write(w.text(w.x.aw_describe()));
}
