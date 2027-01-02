// Lien avec le générateur : chaque appel rend une promesse. Chaque monde a son époque : une demande d'un monde quitté est refusée,
// sinon elle lirait le nouveau avec les indices de l'ancien.
const stale = () => Object.assign(new Error("ce monde n'est plus là"), { stale: true });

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
      if (p.epoch !== this.epoch) p.reject(stale()); else data.error ? p.reject(new Error(data.error)) : p.resolve(data.out);
    };
    this.worker.onerror = e => { for (const p of this.pending.values()) p.reject(new Error(e.message || "le générateur s'est arrêté")); this.pending.clear(); };
  }
  // Un nouveau monde commence : seules les demandes faites par ce lien-ci lui parlent.
  world() {
    const epoch = ++this.epoch;
    return { epoch, ask: (op, args, transfer = []) => this.post(epoch, op, args, transfer) };
  }
  post(epoch, op, args, transfer) {
    if (epoch !== this.epoch) return Promise.reject(stale());
    const id = this.next++;
    return new Promise((resolve, reject) => { this.pending.set(id, { epoch, resolve, reject }); this.worker.postMessage({ id, epoch, op, args }, transfer); });
  }
}
