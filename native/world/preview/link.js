// Lien avec le générateur : chaque appel rend une promesse.
export class Link {
  constructor(onStage) {
    this.worker = new Worker(new URL("./world.worker.js", import.meta.url));
    this.pending = new Map();
    this.next = 1;
    this.epoch = 0;
    this.worker.onmessage = ({ data }) => {
      if (data.stage !== undefined) return onStage(data);
      const p = this.pending.get(data.id);
      if (!p) return;
      this.pending.delete(data.id);
      data.error ? p.reject(new Error(data.error)) : p.resolve(data.out);
    };
    this.worker.onerror = e => { for (const p of this.pending.values()) p.reject(new Error(e.message || "le générateur s'est arrêté")); this.pending.clear(); };
  }
  ask(op, args, transfer = []) {
    const id = this.next++;
    return new Promise((resolve, reject) => { this.pending.set(id, { resolve, reject }); this.worker.postMessage({ id, op, args }, transfer); });
  }
}
