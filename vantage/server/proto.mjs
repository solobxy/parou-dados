// VANTAGE - protocolo binário do tempo real (entradas e snapshots). Igual em UDP e em WebSocket (binário).
// Little-endian. O cliente (game/src/net/proto.gd) lê/escreve exatamente estes formatos.

export const PV = 2;               // versão do protocolo
export const T_INPUT = 1, T_SNAP = 2, T_PING = 3, T_PONG = 4, T_BIND = 5, T_BOUND = 6;
export const EV_SHOT = 1, EV_DMG = 2, EV_SOUND = 3, EV_ABIL = 4, EV_BLIND = 5;

// entrada: tick u32 + mx i8 + mz i8 + yaw u16 + pitch i16 + btn u16 + slot u8 + lag u16 (1/16 tick) = 15 bytes
export const INPUT_SIZE = 15;
export const qYaw = y => { let v = Math.round(y / (2 * Math.PI) * 65536) % 65536; if (v < 0) v += 65536; return v; };
export const dYaw = v => v / 65536 * 2 * Math.PI;
export const qPitch = p => Math.max(-32767, Math.min(32767, Math.round(p / (Math.PI / 2) * 32767)));
export const dPitch = v => v / 32767 * (Math.PI / 2);

export function readInputs(buf, off) {
  // [u32 ackSnap][u8 n][n * INPUT]
  // trama cortada (cliente avariado ou malicioso): nada a ler. Sem isto o readUInt32LE lançava RangeError fora de
  // qualquer try e um único pacote UDP/WebSocket de 1 byte derrubava o servidor inteiro.
  if (!buf || buf.length < off + 5) return { ack: 0, inputs: [] };
  const ack = buf.readUInt32LE(off); const n = buf[off + 4];
  const out = [];
  let o = off + 5;
  for (let k = 0; k < n && o + INPUT_SIZE <= buf.length; k++, o += INPUT_SIZE) {
    out.push({
      tick: buf.readUInt32LE(o),
      mx: buf.readInt8(o + 4) / 127, mz: buf.readInt8(o + 5) / 127,
      yaw: dYaw(buf.readUInt16LE(o + 6)), pitch: dPitch(buf.readInt16LE(o + 8)),
      btn: buf.readUInt16LE(o + 10), slot: buf[o + 12], lag: buf.readUInt16LE(o + 13) / 16,
    });
  }
  return { ack, inputs: out };
}

// escritor simples com buffer que cresce
export class W {
  constructor(n = 1400) { this.b = Buffer.alloc(n); this.o = 0; }
  need(n) { if (this.o + n > this.b.length) { const nb = Buffer.alloc(Math.max(this.b.length * 2, this.o + n)); this.b.copy(nb); this.b = nb; } }
  u8(v) { this.need(1); this.b[this.o++] = v & 255; return this; }
  i8(v) { this.need(1); this.b.writeInt8(Math.max(-128, Math.min(127, v | 0)), this.o); this.o += 1; return this; }
  u16(v) { this.need(2); this.b.writeUInt16LE(Math.max(0, Math.min(65535, v | 0)), this.o); this.o += 2; return this; }
  i16(v) { this.need(2); this.b.writeInt16LE(Math.max(-32768, Math.min(32767, v | 0)), this.o); this.o += 2; return this; }
  u32(v) { this.need(4); this.b.writeUInt32LE(v >>> 0, this.o); this.o += 4; return this; }
  f32(v) { this.need(4); this.b.writeFloatLE(v, this.o); this.o += 4; return this; }
  done() { return this.b.subarray(0, this.o); }
}

// estado próprio completo (para a reconciliação no cliente)
export function writeSelf(w, st, hp, armor) {
  w.f32(st.x).f32(st.y).f32(st.z).f32(st.vx).f32(st.vy).f32(st.vz);
  w.u8((st.ground ? 1 : 0) | (st.crouch ? 2 : 0) | (st.canUse ? 8 : 0) | (st.lock ? 16 : 0));
  w.f32(st.duck).u16(st.prevBtn).u8(st.slot);
  for (let k = 0; k < 3; k++) w.i8(st.inv[k]);
  w.u8(st.ammo[0]).u8(st.ammo[1]).u16(st.res[0]).u16(st.res[1]);
  w.u16(st.equipT).u16(st.reloadT).u16(st.jumpT).u16(st.landT).u16(st.tagT);
  w.f32(st.tagMul).f32(st.fireT).f32(st.spray).u32(st.shots);
  w.u8(st.zoom).u8(st.burst).f32(st.spin);
  // habilidades de movimento e estados que a simulação usa
  w.u16(st.mvBtn[0]).u8(st.mvKind[0]).u8(st.mvN[0]).u16(st.mvBtn[1]).u8(st.mvKind[1]).u8(st.mvN[1]);
  w.u8(st.dashT).f32(st.dashX).f32(st.dashZ).u16(st.slowT).f32(st.slowMul).u16(st.concT);
  w.u8(hp).u8(armor);
}
