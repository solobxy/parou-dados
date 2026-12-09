// «<NOME> DESTROYED»: o efeito de parede partida leva quem a partiu no último campo
import { Abilities, FX } from '../abilities.mjs';
const self = { m: { tick: 10 }, fx: [] };
const b = { hp: 30, end: 99, owner: 3, x: 1, y: 2, z: 3 };
Abilities.prototype.hurtBarrier.call(self, b, 20, 7);
if (self.fx.length) throw new Error('partiu cedo de mais');
Abilities.prototype.hurtBarrier.call(self, b, 20, 7);
const f = self.fx[0];
if (!f || f[0] !== FX.BARRIER_BREAK || f[1] !== 3 || f[5] !== 7) throw new Error('efeito errado ' + JSON.stringify(f));
Abilities.prototype.hurtBarrier.call(self, { hp: 5, end: 99, owner: 3, x: 0, y: 0, z: 0 }, 20);
if (self.fx[1][5] !== 0) throw new Error('sem autor devia ser 0');
console.log('BARREIRA OK');
