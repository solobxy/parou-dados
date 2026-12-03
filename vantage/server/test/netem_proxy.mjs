// Proxy UDP que simula rede móvel má entre o cliente e o servidor: atraso, variação (jitter) e perda de pacotes,
// nos dois sentidos. Uso: node test/netem_proxy.mjs <porta_local> <porta_servidor> <atraso_ms> <jitter_ms> <perda_0a1>
// Ex.: node test/netem_proxy.mjs 7802 7801 60 15 0.03   (≈120 ms de ida e volta, 3% de perda)
import dgram from 'node:dgram';
const [LP, SP, DELAY, JIT, LOSS] = process.argv.slice(2).map(Number);
const front = dgram.createSocket('udp4');
const back = dgram.createSocket('udp4');
let client = null;
let sent = 0, dropped = 0;
// jitter com ordem preservada na maior parte (redes reais reordenam pouco): atraso = base + |gauss|*jitter
const gauss = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
const later = (fn) => { if (Math.random() < LOSS) { dropped++; return; } sent++; setTimeout(fn, Math.max(0, DELAY + Math.abs(gauss()) * JIT)); };
front.on('message', (msg, r) => { client = r; later(() => back.send(msg, SP, '127.0.0.1')); });
back.on('message', (msg) => { if (client) later(() => front.send(msg, client.port, client.address)); });
front.bind(LP, '127.0.0.1');
back.bind(0, '127.0.0.1');
setInterval(() => console.log(`netem: ${sent} enviados, ${dropped} perdidos (${(100 * dropped / Math.max(1, sent + dropped)).toFixed(1)}%)`), 30000).unref();
