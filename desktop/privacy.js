// Injected into web documents only when the user enables graphics protection.
// The session seed lives in the host process. No identifier is persisted.
(() => {
  "use strict";
  const session = [__SESSION_WORDS__];
  const ancestors = location.ancestorOrigins;
  const top = ancestors && ancestors.length ? ancestors[ancestors.length - 1] : location.origin;
  const partition = top + "\n" + location.origin;

  function mix(x) {
    x = Math.imul(x ^ (x >>> 16), 0x7feb352d);
    x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
    return (x ^ (x >>> 16)) >>> 0;
  }
  let salt = session.reduce((x, w) => mix(x ^ w), 2166136261);
  for (let i = 0; i < partition.length; i++) salt = mix(salt ^ partition.charCodeAt(i));

  // Preserve the drawn surface. Limit changes to 8-bit readbacks of at most
  // one megapixel. Keep crop coordinates consistent with full-size exports.
  const maxPixels = 1024 * 1024;
  function vary(image, sx, sy) {
    const {width, height, data} = image;
    if (!(data instanceof Uint8ClampedArray) || width * height > maxPixels) return image;
    for (let y = 0, n = 0; y < height; y++) {
      const row = mix(salt ^ Math.imul(sy + y, 0x9e3779b1));
      for (let x = 0; x < width; x++, n += 4) {
        if (data[n + 3] === 0) continue;
        const mask = mix(row ^ (sx + x));
        if ((mask & 7) === 0) data[n + ((mask >>> 8) % 3)] ^= 1;
      }
    }
    return image;
  }
  function wrapReadback(proto) {
    if (!proto || !proto.getImageData) return;
    const read = proto.getImageData;
    proto.getImageData = function (x, y, w, h) {
      const data = Reflect.apply(read, this, arguments);
      return vary(data, (x | 0) + Math.min(0, w | 0), (y | 0) + Math.min(0, h | 0));
    };
  }
  if (globalThis.CanvasRenderingContext2D && globalThis.HTMLCanvasElement) {
    const canvas = HTMLCanvasElement.prototype;
    const context = CanvasRenderingContext2D.prototype;
    const read = context.getImageData;
    const write = context.putImageData;
    const draw = context.drawImage;
    wrapReadback(context);
    for (const name of ["toBlob", "toDataURL"]) {
      const encode = canvas[name];
      canvas[name] = function () {
        const width = this.width, height = this.height;
        if (!width || !height || width * height > maxPixels) return Reflect.apply(encode, this, arguments);
        const copy = document.createElement("canvas");
        copy.width = width;
        copy.height = height;
        const ctx = copy.getContext("2d", {willReadFrequently: true});
        if (!ctx) return Reflect.apply(encode, this, arguments);
        draw.call(ctx, this, 0, 0);
        // A tainted source stays tainted and the platform's SecurityError propagates.
        const data = read.call(ctx, 0, 0, width, height);
        write.call(ctx, vary(data, 0, 0), 0, 0);
        return Reflect.apply(encode, copy, arguments);
      };
    }
  }
  wrapReadback(globalThis.OffscreenCanvasRenderingContext2D?.prototype);

  // Reorder the extension list deterministically without inventing capabilities.
  for (const gl of [globalThis.WebGLRenderingContext, globalThis.WebGL2RenderingContext]) {
    if (!gl) continue;
    const original = gl.prototype.getSupportedExtensions;
    gl.prototype.getSupportedExtensions = function () {
      const list = Reflect.apply(original, this, arguments);
      if (!list) return list;
      for (let n = list.length - 1; n > 0; n--) {
        const j = mix(salt ^ n) % (n + 1);
        [list[n], list[j]] = [list[j], list[n]];
      }
      return list;
    };
  }
})();
