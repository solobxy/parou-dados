// Grupos por código (como o convite do Valorant): o líder cria um grupo e recebe um código de 5 letras; os amigos
// entram com o código (até 5). Só o líder põe o grupo na fila; o grupo joga sempre na mesma equipa.
// As ligações são objetos com .json(msg), .profile e .closed (as do servidor ou falsas nos testes).
const ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';   // sem 0/O e 1/I, que se confundem ao ditar o código

export class Parties {
  constructor(max = 5, onChange = null) {
    this.max = max;
    this.byCode = new Map();
    this.byConn = new Map();
    this.onChange = onChange;   // (party) => void, quando entra ou sai alguém (o servidor tira o grupo da fila)
  }
  of(c) { return this.byConn.get(c) || null; }
  isLeader(c) { const p = this.of(c); return !!p && p.members[0] === c; }
  newCode() {
    for (;;) {
      let s = '';
      for (let i = 0; i < 5; i++) s += ALPHA[Math.floor(Math.random() * ALPHA.length)];
      if (!this.byCode.has(s)) return s;
    }
  }
  create(c) {
    const cur = this.of(c);
    if (cur) return cur;
    const p = { code: this.newCode(), members: [c] };
    this.byCode.set(p.code, p); this.byConn.set(c, p);
    this.send(p);
    return p;
  }
  join(c, code) {
    const p = this.byCode.get(String(code || '').trim().toUpperCase());
    if (!p) return { ok: false, why: 'No party with that code.' };
    if (p.members.includes(c)) return { ok: true };
    if (p.members.length >= this.max) return { ok: false, why: 'That party is full.' };
    if (c.match) return { ok: false, why: 'Finish your match first.' };
    if (p.members.some(m => m.match)) return { ok: false, why: 'That party is in a match.' };
    this.leave(c);
    p.members.push(c); this.byConn.set(c, p);
    if (this.onChange) this.onChange(p);
    this.send(p);
    return { ok: true };
  }
  leave(c) {
    const p = this.of(c);
    if (!p) return;
    p.members = p.members.filter(m => m !== c);
    this.byConn.delete(c);
    if (!c.closed) c.json({ t: 'party', code: null });
    if (!p.members.length) { this.byCode.delete(p.code); return; }
    if (this.onChange) this.onChange(p);
    this.send(p);
  }
  // estado para cada membro (o próprio marcado com me, o líder é o primeiro)
  send(p) {
    const list = p.members.map(m => {
      const pr = m.profile || {};
      return { name: pr.name || 'Agent', card: pr.card || 'turf', title: pr.title || '', level: pr.level || 1, agent: pr.lastAgent || '' };
    });
    p.members.forEach((m, i) => { if (!m.closed) m.json({ t: 'party', code: p.code, leader: 0, me: i, max: this.max, members: list }); });
  }
}

// Fila: cada entrada pode ter .group (código do grupo). Escolhe grupos inteiros, por ordem de chegada, até `cap` jogadores.
export function takeGroups(entries, cap) {
  const groups = [];
  const seen = new Map();
  for (const e of entries) {
    const k = e.group || e;
    if (!seen.has(k)) { const g = []; seen.set(k, g); groups.push(g); }
    seen.get(k).push(e);
  }
  const take = [];
  for (const g of groups) if (take.length + g.length <= cap) take.push(...g);
  return take;
}

// Equipas: grupos inteiros na mesma equipa (os maiores primeiro, cada um para a equipa com menos gente que ainda tenha
// lugar). Devolve um Map entrada -> equipa (0/1).
export function assignTeams(entries, teamSize) {
  const groups = new Map();
  for (const e of entries) { const k = e.group || e; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(e); }
  const gl = [...groups.values()].sort((a, b) => b.length - a.length);
  const n = [0, 0], out = new Map();
  for (const g of gl) {
    let t = n[0] <= n[1] ? 0 : 1;
    if (n[t] + g.length > teamSize) t = 1 - t;
    for (const e of g) out.set(e, t);
    n[t] += g.length;
  }
  return out;
}
