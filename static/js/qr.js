import qrcode from './qrcode.js';
export function qr(t, s = 160) { const q = qrcode(0, 'M'); q.addData(t); q.make(); return q.createSvgTag({ cellSize: 4, margin: 8, scalable: true }).replace('<svg ', `<svg width="${s}" height="${s}" aria-label="QR code" `) }
