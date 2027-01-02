import {createRequire as __cr} from 'node:module';const require=__cr(import.meta.url);
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __require = /* @__PURE__ */ ((x) => typeof require !== "undefined" ? require : typeof Proxy !== "undefined" ? new Proxy(x, {
  get: (a, b) => (typeof require !== "undefined" ? require : a)[b]
}) : x)(function(x) {
  if (typeof require !== "undefined") return require.apply(this, arguments);
  throw Error('Dynamic require of "' + x + '" is not supported');
});
var __commonJS = (cb, mod) => function __require2() {
  try {
    return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
  } catch (e) {
    throw mod = 0, e;
  }
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// node_modules/ws/lib/constants.js
var require_constants = __commonJS({
  "node_modules/ws/lib/constants.js"(exports, module) {
    "use strict";
    var BINARY_TYPES = ["nodebuffer", "arraybuffer", "fragments"];
    var hasBlob = typeof Blob !== "undefined";
    if (hasBlob) BINARY_TYPES.push("blob");
    module.exports = {
      BINARY_TYPES,
      CLOSE_TIMEOUT: 3e4,
      EMPTY_BUFFER: Buffer.alloc(0),
      GUID: "258EAFA5-E914-47DA-95CA-C5AB0DC85B11",
      hasBlob,
      kForOnEventAttribute: /* @__PURE__ */ Symbol("kIsForOnEventAttribute"),
      kListener: /* @__PURE__ */ Symbol("kListener"),
      kStatusCode: /* @__PURE__ */ Symbol("status-code"),
      kWebSocket: /* @__PURE__ */ Symbol("websocket"),
      NOOP: () => {
      }
    };
  }
});

// node_modules/ws/lib/buffer-util.js
var require_buffer_util = __commonJS({
  "node_modules/ws/lib/buffer-util.js"(exports, module) {
    "use strict";
    var { websocketMask, websocketUnmask } = __require("http");
    var {
      types: { isAnyArrayBuffer }
    } = __require("util");
    var { EMPTY_BUFFER } = require_constants();
    var FastBuffer = Buffer[Symbol.species];
    function concat(list, totalLength) {
      if (list.length === 0) return EMPTY_BUFFER;
      if (list.length === 1) return list[0];
      const target = Buffer.allocUnsafe(totalLength);
      let offset = 0;
      for (let i = 0; i < list.length; i++) {
        const buf = list[i];
        target.set(buf, offset);
        offset += buf.length;
      }
      if (offset < totalLength) {
        return new FastBuffer(target.buffer, target.byteOffset, offset);
      }
      return target;
    }
    function concatSlow(list, totalLength) {
      if (list.length === 0) return EMPTY_BUFFER;
      if (list.length === 1) {
        const buf = list[0];
        if (buf.length === buf.buffer.byteLength) return buf;
        const target2 = Buffer.allocUnsafeSlow(buf.length);
        target2.set(buf);
        return target2;
      }
      const target = Buffer.allocUnsafeSlow(totalLength);
      let offset = 0;
      for (let i = 0; i < list.length; i++) {
        const buf = list[i];
        target.set(buf, offset);
        offset += buf.length;
      }
      if (offset < totalLength) {
        return new FastBuffer(target.buffer, target.byteOffset, offset);
      }
      return target;
    }
    function _mask(source, mask, output, offset, length) {
      for (let i = 0; i < length; i++) {
        output[offset + i] = source[i] ^ mask[i & 3];
      }
    }
    function _unmask(buffer, mask) {
      for (let i = 0; i < buffer.length; i++) {
        buffer[i] ^= mask[i & 3];
      }
    }
    function toArrayBuffer(buf) {
      if (buf.length === buf.buffer.byteLength) {
        return buf.buffer;
      }
      return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length);
    }
    function toBuffer(data) {
      toBuffer.readOnly = true;
      if (Buffer.isBuffer(data)) return data;
      let buf;
      if (isAnyArrayBuffer(data)) {
        buf = new FastBuffer(data);
      } else if (ArrayBuffer.isView(data)) {
        buf = new FastBuffer(data.buffer, data.byteOffset, data.byteLength);
      } else {
        buf = Buffer.from(data);
        toBuffer.readOnly = false;
      }
      return buf;
    }
    module.exports = {
      concat,
      concatSlow,
      mask: _mask,
      toArrayBuffer,
      toBuffer,
      unmask: _unmask
    };
    if (websocketMask) {
      module.exports.mask = function(source, mask, output, offset, length) {
        if (length < 24) _mask(source, mask, output, offset, length);
        else websocketMask(source, mask, output, offset, length);
      };
      module.exports.unmask = function(buffer, mask) {
        if (buffer.length < 24) _unmask(buffer, mask);
        else websocketUnmask(buffer, mask);
      };
    } else if (!process.env.WS_NO_BUFFER_UTIL) {
      try {
        const bufferUtil = __require("bufferutil");
        module.exports.mask = function(source, mask, output, offset, length) {
          if (length < 48) _mask(source, mask, output, offset, length);
          else bufferUtil.mask(source, mask, output, offset, length);
        };
        module.exports.unmask = function(buffer, mask) {
          if (buffer.length < 32) _unmask(buffer, mask);
          else bufferUtil.unmask(buffer, mask);
        };
      } catch (e) {
      }
    }
  }
});

// node_modules/ws/lib/limiter.js
var require_limiter = __commonJS({
  "node_modules/ws/lib/limiter.js"(exports, module) {
    "use strict";
    var kDone = /* @__PURE__ */ Symbol("kDone");
    var kRun = /* @__PURE__ */ Symbol("kRun");
    var Limiter = class {
      /**
       * Creates a new `Limiter`.
       *
       * @param {Number} [concurrency=Infinity] The maximum number of jobs allowed
       *     to run concurrently
       */
      constructor(concurrency) {
        this[kDone] = () => {
          this.pending--;
          this[kRun]();
        };
        this.concurrency = concurrency || Infinity;
        this.jobs = [];
        this.pending = 0;
      }
      /**
       * Adds a job to the queue.
       *
       * @param {Function} job The job to run
       * @public
       */
      add(job) {
        this.jobs.push(job);
        this[kRun]();
      }
      /**
       * Removes a job from the queue and runs it if possible.
       *
       * @private
       */
      [kRun]() {
        if (this.pending === this.concurrency) return;
        if (this.jobs.length) {
          const job = this.jobs.shift();
          this.pending++;
          job(this[kDone]);
        }
      }
    };
    module.exports = Limiter;
  }
});

// node_modules/ws/lib/permessage-deflate.js
var require_permessage_deflate = __commonJS({
  "node_modules/ws/lib/permessage-deflate.js"(exports, module) {
    "use strict";
    var zlib = __require("zlib");
    var bufferUtil = require_buffer_util();
    var Limiter = require_limiter();
    var { kStatusCode, NOOP } = require_constants();
    var FastBuffer = Buffer[Symbol.species];
    var TRAILER = Buffer.from([0, 0, 255, 255]);
    var kPerMessageDeflate = /* @__PURE__ */ Symbol("permessage-deflate");
    var kTotalLength = /* @__PURE__ */ Symbol("total-length");
    var kCallback = /* @__PURE__ */ Symbol("callback");
    var kBuffers = /* @__PURE__ */ Symbol("buffers");
    var windowBitsRegex = /^(?:[89]|1[0-5])$/;
    var zlibLimiter;
    var PerMessageDeflate2 = class {
      /**
       * Creates a PerMessageDeflate instance.
       *
       * @param {Object} [options] Configuration options
       * @param {(Boolean|Number)} [options.clientMaxWindowBits] Advertise support
       *     for, or request, a custom client window size
       * @param {Boolean} [options.clientNoContextTakeover=false] Advertise/
       *     acknowledge disabling of client context takeover
       * @param {Number} [options.concurrencyLimit=10] The number of concurrent
       *     calls to zlib
       * @param {Boolean} [options.isServer=false] Create the instance in either
       *     server or client mode
       * @param {Number} [options.maxPayload=0] The maximum allowed message length
       * @param {(Boolean|Number)} [options.serverMaxWindowBits] Request/confirm the
       *     use of a custom server window size
       * @param {Boolean} [options.serverNoContextTakeover=false] Request/accept
       *     disabling of server context takeover
       * @param {Number} [options.threshold=1024] Size (in bytes) below which
       *     messages should not be compressed if context takeover is disabled
       * @param {Object} [options.zlibDeflateOptions] Options to pass to zlib on
       *     deflate
       * @param {Object} [options.zlibInflateOptions] Options to pass to zlib on
       *     inflate
       */
      constructor(options) {
        this._options = options || {};
        this._threshold = this._options.threshold !== void 0 ? this._options.threshold : 1024;
        this._maxPayload = this._options.maxPayload | 0;
        this._isServer = !!this._options.isServer;
        this._deflate = null;
        this._inflate = null;
        this.params = null;
        if (!zlibLimiter) {
          const concurrency = this._options.concurrencyLimit !== void 0 ? this._options.concurrencyLimit : 10;
          zlibLimiter = new Limiter(concurrency);
        }
      }
      /**
       * @type {String}
       */
      static get extensionName() {
        return "permessage-deflate";
      }
      /**
       * Create an extension negotiation offer.
       *
       * @return {Object} Extension parameters
       * @public
       */
      offer() {
        const params = {};
        if (this._options.serverNoContextTakeover) {
          params.server_no_context_takeover = true;
        }
        if (this._options.clientNoContextTakeover) {
          params.client_no_context_takeover = true;
        }
        if (this._options.serverMaxWindowBits) {
          params.server_max_window_bits = this._options.serverMaxWindowBits;
        }
        if (this._options.clientMaxWindowBits) {
          params.client_max_window_bits = this._options.clientMaxWindowBits;
        } else if (this._options.clientMaxWindowBits == null) {
          params.client_max_window_bits = true;
        }
        return params;
      }
      /**
       * Accept an extension negotiation offer/response.
       *
       * @param {Array} configurations The extension negotiation offers/response
       * @return {Object} Accepted configuration
       * @public
       */
      accept(configurations) {
        configurations = this.normalizeParams(configurations);
        this.params = this._isServer ? this.acceptAsServer(configurations) : this.acceptAsClient(configurations);
        return this.params;
      }
      /**
       * Releases all resources used by the extension.
       *
       * @public
       */
      cleanup() {
        if (this._inflate) {
          this._inflate.close();
          this._inflate = null;
        }
        if (this._deflate) {
          const callback = this._deflate[kCallback];
          this._deflate.close();
          this._deflate = null;
          if (callback) {
            callback(
              new Error(
                "The deflate stream was closed while data was being processed"
              )
            );
          }
        }
      }
      /**
       *  Accept an extension negotiation offer.
       *
       * @param {Array} offers The extension negotiation offers
       * @return {Object} Accepted configuration
       * @private
       */
      acceptAsServer(offers) {
        const opts = this._options;
        const accepted = offers.find((params) => {
          if (opts.serverNoContextTakeover === false && params.server_no_context_takeover || params.server_max_window_bits && (opts.serverMaxWindowBits === false || typeof opts.serverMaxWindowBits === "number" && opts.serverMaxWindowBits > params.server_max_window_bits) || typeof opts.clientMaxWindowBits === "number" && (typeof params.client_max_window_bits === "number" ? opts.clientMaxWindowBits > params.client_max_window_bits : !params.client_max_window_bits)) {
            return false;
          }
          return true;
        });
        if (!accepted) {
          throw new Error("None of the extension offers can be accepted");
        }
        if (opts.serverNoContextTakeover) {
          accepted.server_no_context_takeover = true;
        }
        if (opts.clientNoContextTakeover) {
          accepted.client_no_context_takeover = true;
        }
        if (typeof opts.serverMaxWindowBits === "number") {
          accepted.server_max_window_bits = opts.serverMaxWindowBits;
        }
        if (typeof opts.clientMaxWindowBits === "number") {
          accepted.client_max_window_bits = opts.clientMaxWindowBits;
        } else if (accepted.client_max_window_bits === true || opts.clientMaxWindowBits === false) {
          delete accepted.client_max_window_bits;
        }
        return accepted;
      }
      /**
       * Accept the extension negotiation response.
       *
       * @param {Array} response The extension negotiation response
       * @return {Object} Accepted configuration
       * @private
       */
      acceptAsClient(response) {
        if (response.length > 1) {
          throw new Error("Multiple extension negotiation responses");
        }
        const params = response[0];
        if (!params.client_no_context_takeover) {
          if (this._options.clientNoContextTakeover) {
            params.client_no_context_takeover = true;
          }
        } else if (this._options.clientNoContextTakeover === false) {
          throw new Error('Unexpected parameter "client_no_context_takeover"');
        }
        if (this._options.serverNoContextTakeover && !params.server_no_context_takeover) {
          throw new Error('Missing parameter "server_no_context_takeover"');
        }
        if (!params.client_max_window_bits) {
          if (typeof this._options.clientMaxWindowBits === "number") {
            params.client_max_window_bits = this._options.clientMaxWindowBits;
          }
        } else if (this._options.clientMaxWindowBits === false || typeof this._options.clientMaxWindowBits === "number" && params.client_max_window_bits > this._options.clientMaxWindowBits) {
          throw new Error(
            'Unexpected or invalid parameter "client_max_window_bits"'
          );
        }
        if (typeof this._options.serverMaxWindowBits === "number" && (!params.server_max_window_bits || params.server_max_window_bits > this._options.serverMaxWindowBits)) {
          throw new Error('Missing or invalid parameter "server_max_window_bits"');
        }
        return params;
      }
      /**
       * Normalize parameters.
       *
       * @param {Array} configurations The extension negotiation offers/response
       * @return {Array} The offers/response with normalized parameters
       * @private
       */
      normalizeParams(configurations) {
        configurations.forEach((params) => {
          Object.keys(params).forEach((key) => {
            let value = params[key];
            if (value.length > 1) {
              throw new Error(`Parameter "${key}" must have only a single value`);
            }
            value = value[0];
            if (key === "client_max_window_bits") {
              if (value !== true) {
                if (!windowBitsRegex.test(value)) {
                  throw new TypeError(
                    `Invalid value for parameter "${key}": ${value}`
                  );
                }
                value = +value;
              } else if (!this._isServer) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
            } else if (key === "server_max_window_bits") {
              if (!windowBitsRegex.test(value)) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
              value = +value;
            } else if (key === "client_no_context_takeover" || key === "server_no_context_takeover") {
              if (value !== true) {
                throw new TypeError(
                  `Invalid value for parameter "${key}": ${value}`
                );
              }
            } else {
              throw new Error(`Unknown parameter "${key}"`);
            }
            params[key] = value;
          });
        });
        return configurations;
      }
      /**
       * Decompress data. Concurrency limited.
       *
       * @param {Buffer} data Compressed data
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @public
       */
      decompress(data, fin, callback) {
        zlibLimiter.add((done) => {
          this._decompress(data, fin, (err, result) => {
            done();
            callback(err, result);
          });
        });
      }
      /**
       * Compress data. Concurrency limited.
       *
       * @param {(Buffer|String)} data Data to compress
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @public
       */
      compress(data, fin, callback) {
        zlibLimiter.add((done) => {
          this._compress(data, fin, (err, result) => {
            done();
            callback(err, result);
          });
        });
      }
      /**
       * Decompress data.
       *
       * @param {Buffer} data Compressed data
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @private
       */
      _decompress(data, fin, callback) {
        const endpoint = this._isServer ? "client" : "server";
        if (!this._inflate) {
          const key = `${endpoint}_max_window_bits`;
          const windowBits = typeof this.params[key] !== "number" ? zlib.Z_DEFAULT_WINDOWBITS : this.params[key];
          this._inflate = zlib.createInflateRaw({
            ...this._options.zlibInflateOptions,
            windowBits
          });
          this._inflate[kPerMessageDeflate] = this;
          this._inflate[kTotalLength] = 0;
          this._inflate[kBuffers] = [];
          this._inflate.on("error", inflateOnError);
          this._inflate.on("data", inflateOnData);
        }
        this._inflate[kCallback] = callback;
        this._inflate.write(data);
        if (fin) this._inflate.write(TRAILER);
        this._inflate.flush(() => {
          if (!this._inflate) {
            return;
          }
          const concat = fin ? bufferUtil.concat : bufferUtil.concatSlow;
          const data2 = concat(this._inflate[kBuffers], this._inflate[kTotalLength]);
          if (this._inflate._readableState.endEmitted) {
            this._inflate.close();
            this._inflate = null;
          } else {
            this._inflate[kTotalLength] = 0;
            this._inflate[kBuffers] = [];
            if (fin && this.params[`${endpoint}_no_context_takeover`]) {
              this._inflate.reset();
            }
          }
          callback(null, data2);
        });
      }
      /**
       * Compress data.
       *
       * @param {(Buffer|String)} data Data to compress
       * @param {Boolean} fin Specifies whether or not this is the last fragment
       * @param {Function} callback Callback
       * @private
       */
      _compress(data, fin, callback) {
        const endpoint = this._isServer ? "server" : "client";
        if (!this._deflate) {
          const key = `${endpoint}_max_window_bits`;
          const windowBits = typeof this.params[key] !== "number" ? zlib.Z_DEFAULT_WINDOWBITS : this.params[key];
          this._deflate = zlib.createDeflateRaw({
            ...this._options.zlibDeflateOptions,
            windowBits
          });
          this._deflate[kTotalLength] = 0;
          this._deflate[kBuffers] = [];
          this._deflate.on("data", deflateOnData);
        }
        this._deflate[kCallback] = callback;
        this._deflate.write(data);
        this._deflate.flush(zlib.Z_SYNC_FLUSH, () => {
          if (!this._deflate) {
            return;
          }
          let data2 = bufferUtil.concat(
            this._deflate[kBuffers],
            this._deflate[kTotalLength]
          );
          if (fin) {
            data2 = new FastBuffer(data2.buffer, data2.byteOffset, data2.length - 4);
          }
          this._deflate[kCallback] = null;
          this._deflate[kTotalLength] = 0;
          this._deflate[kBuffers] = [];
          if (fin && this.params[`${endpoint}_no_context_takeover`]) {
            this._deflate.reset();
          }
          callback(null, data2);
        });
      }
    };
    module.exports = PerMessageDeflate2;
    function deflateOnData(chunk) {
      this[kBuffers].push(chunk);
      this[kTotalLength] += chunk.length;
    }
    function inflateOnData(chunk) {
      this[kTotalLength] += chunk.length;
      if (this[kPerMessageDeflate]._maxPayload < 1 || this[kTotalLength] <= this[kPerMessageDeflate]._maxPayload) {
        this[kBuffers].push(chunk);
        return;
      }
      this.removeListener("data", inflateOnData);
      this.removeListener("error", inflateOnError);
      this.on("error", NOOP);
      this.close();
      this[kPerMessageDeflate]._inflate = null;
      const err = new RangeError("Max payload size exceeded");
      err.code = "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH";
      err[kStatusCode] = 1009;
      this[kCallback](err);
    }
    function inflateOnError(err) {
      this[kPerMessageDeflate]._inflate = null;
      err[kStatusCode] = 1007;
      this[kCallback](err);
    }
  }
});

// node_modules/ws/lib/validation.js
var require_validation = __commonJS({
  "node_modules/ws/lib/validation.js"(exports, module) {
    "use strict";
    var { isUtf8 } = __require("buffer");
    var { hasBlob } = require_constants();
    var tokenChars = [
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      // 0 - 15
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      // 16 - 31
      0,
      1,
      0,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      1,
      1,
      0,
      1,
      1,
      0,
      // 32 - 47
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      0,
      0,
      0,
      0,
      // 48 - 63
      0,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      // 64 - 79
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      0,
      0,
      1,
      1,
      // 80 - 95
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      // 96 - 111
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      1,
      0,
      1,
      0,
      1,
      0
      // 112 - 127
    ];
    function isValidStatusCode(code) {
      return code >= 1e3 && code <= 1014 && code !== 1004 && code !== 1005 && code !== 1006 || code >= 3e3 && code <= 4999;
    }
    function _isValidUTF8(buf) {
      const len = buf.length;
      let i = 0;
      while (i < len) {
        if ((buf[i] & 128) === 0) {
          i++;
        } else if ((buf[i] & 224) === 192) {
          if (i + 1 === len || (buf[i + 1] & 192) !== 128 || (buf[i] & 254) === 192) {
            return false;
          }
          i += 2;
        } else if ((buf[i] & 240) === 224) {
          if (i + 2 >= len || (buf[i + 1] & 192) !== 128 || (buf[i + 2] & 192) !== 128 || buf[i] === 224 && (buf[i + 1] & 224) === 128 || // Overlong
          buf[i] === 237 && (buf[i + 1] & 224) === 160) {
            return false;
          }
          i += 3;
        } else if ((buf[i] & 248) === 240) {
          if (i + 3 >= len || (buf[i + 1] & 192) !== 128 || (buf[i + 2] & 192) !== 128 || (buf[i + 3] & 192) !== 128 || buf[i] === 240 && (buf[i + 1] & 240) === 128 || // Overlong
          buf[i] === 244 && buf[i + 1] > 143 || buf[i] > 244) {
            return false;
          }
          i += 4;
        } else {
          return false;
        }
      }
      return true;
    }
    function isBlob(value) {
      return hasBlob && typeof value === "object" && typeof value.arrayBuffer === "function" && typeof value.type === "string" && typeof value.stream === "function" && (value[Symbol.toStringTag] === "Blob" || value[Symbol.toStringTag] === "File");
    }
    module.exports = {
      isBlob,
      isValidStatusCode,
      isValidUTF8: _isValidUTF8,
      tokenChars
    };
    if (isUtf8) {
      module.exports.isValidUTF8 = function(buf) {
        return buf.length < 24 ? _isValidUTF8(buf) : isUtf8(buf);
      };
    } else if (!process.env.WS_NO_UTF_8_VALIDATE) {
      try {
        const isValidUTF8 = __require("utf-8-validate");
        module.exports.isValidUTF8 = function(buf) {
          return buf.length < 32 ? _isValidUTF8(buf) : isValidUTF8(buf);
        };
      } catch (e) {
      }
    }
  }
});

// node_modules/ws/lib/receiver.js
var require_receiver = __commonJS({
  "node_modules/ws/lib/receiver.js"(exports, module) {
    "use strict";
    var { Writable } = __require("stream");
    var PerMessageDeflate2 = require_permessage_deflate();
    var {
      BINARY_TYPES,
      EMPTY_BUFFER,
      kStatusCode,
      kWebSocket
    } = require_constants();
    var { concat, toArrayBuffer, unmask } = require_buffer_util();
    var { isValidStatusCode, isValidUTF8 } = require_validation();
    var FastBuffer = Buffer[Symbol.species];
    var GET_INFO = 0;
    var GET_PAYLOAD_LENGTH_16 = 1;
    var GET_PAYLOAD_LENGTH_64 = 2;
    var GET_MASK = 3;
    var GET_DATA = 4;
    var INFLATING = 5;
    var DEFER_EVENT = 6;
    var Receiver2 = class extends Writable {
      /**
       * Creates a Receiver instance.
       *
       * @param {Object} [options] Options object
       * @param {Boolean} [options.allowSynchronousEvents=true] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {String} [options.binaryType=nodebuffer] The type for binary data
       * @param {Object} [options.extensions] An object containing the negotiated
       *     extensions
       * @param {Boolean} [options.isServer=false] Specifies whether to operate in
       *     client or server mode
       * @param {Number} [options.maxBufferedChunks=0] The maximum number of
       *     buffered data chunks
       * @param {Number} [options.maxFragments=0] The maximum number of message
       *     fragments
       * @param {Number} [options.maxPayload=0] The maximum allowed message length
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       */
      constructor(options = {}) {
        super();
        this._allowSynchronousEvents = options.allowSynchronousEvents !== void 0 ? options.allowSynchronousEvents : true;
        this._binaryType = options.binaryType || BINARY_TYPES[0];
        this._extensions = options.extensions || {};
        this._isServer = !!options.isServer;
        this._maxBufferedChunks = options.maxBufferedChunks | 0;
        this._maxFragments = options.maxFragments | 0;
        this._maxPayload = options.maxPayload | 0;
        this._skipUTF8Validation = !!options.skipUTF8Validation;
        this[kWebSocket] = void 0;
        this._bufferedBytes = 0;
        this._buffers = [];
        this._headIndex = 0;
        this._compressed = false;
        this._payloadLength = 0;
        this._mask = void 0;
        this._fragmented = 0;
        this._masked = false;
        this._fin = false;
        this._opcode = 0;
        this._totalPayloadLength = 0;
        this._messageLength = 0;
        this._numFragments = 0;
        this._fragments = [];
        this._errored = false;
        this._loop = false;
        this._state = GET_INFO;
      }
      /**
       * Implements `Writable.prototype._write()`.
       *
       * @param {Buffer} chunk The chunk of data to write
       * @param {String} encoding The character encoding of `chunk`
       * @param {Function} cb Callback
       * @private
       */
      _write(chunk, encoding, cb) {
        if (this._errored || this._opcode === 8 && this._state === GET_INFO) {
          cb();
          return;
        }
        if (this._maxBufferedChunks > 0 && this._buffers.length >= this._maxBufferedChunks) {
          cb(
            this.createError(
              RangeError,
              "Too many buffered chunks",
              false,
              1008,
              "WS_ERR_TOO_MANY_BUFFERED_PARTS"
            )
          );
          return;
        }
        this._bufferedBytes += chunk.length;
        this._buffers.push(chunk);
        this.startLoop(cb);
      }
      /**
       * Consumes `n` bytes from the buffered data.
       *
       * @param {Number} n The number of bytes to consume
       * @return {Buffer} The consumed bytes
       * @private
       */
      consume(n) {
        this._bufferedBytes -= n;
        const head = this._buffers[this._headIndex];
        if (n === head.length) {
          this._headIndex++;
          if (!this._fin && !this._compressed && this._state === GET_DATA && head.length !== head.buffer.byteLength) {
            const dst2 = Buffer.allocUnsafeSlow(n);
            dst2.set(head);
            return dst2;
          }
          return head;
        }
        if (n < head.length) {
          this._buffers[this._headIndex] = new FastBuffer(
            head.buffer,
            head.byteOffset + n,
            head.length - n
          );
          if (!this._fin && !this._compressed && this._state === GET_DATA) {
            const dst2 = Buffer.allocUnsafeSlow(n);
            dst2.set(new Uint8Array(head.buffer, head.byteOffset, n));
            return dst2;
          }
          return new FastBuffer(head.buffer, head.byteOffset, n);
        }
        let dst;
        if (!this._fin && !this._compressed && this._state === GET_DATA) {
          dst = Buffer.allocUnsafeSlow(n);
        } else {
          dst = Buffer.allocUnsafe(n);
        }
        do {
          const buf = this._buffers[this._headIndex];
          const offset = dst.length - n;
          if (n >= buf.length) {
            dst.set(buf, offset);
            this._headIndex++;
          } else {
            dst.set(new Uint8Array(buf.buffer, buf.byteOffset, n), offset);
            this._buffers[this._headIndex] = new FastBuffer(
              buf.buffer,
              buf.byteOffset + n,
              buf.length - n
            );
          }
          n -= buf.length;
        } while (n > 0);
        return dst;
      }
      /**
       * Flushes already consumed buffers.
       *
       * @private
       */
      flushConsumedBuffers() {
        if (this._headIndex === 0) return;
        this._buffers.splice(0, this._headIndex);
        this._headIndex = 0;
      }
      /**
       * Starts the parsing loop.
       *
       * @param {Function} cb Callback
       * @private
       */
      startLoop(cb) {
        this._loop = true;
        do {
          switch (this._state) {
            case GET_INFO:
              this.getInfo(cb);
              break;
            case GET_PAYLOAD_LENGTH_16:
              this.getPayloadLength16(cb);
              break;
            case GET_PAYLOAD_LENGTH_64:
              this.getPayloadLength64(cb);
              break;
            case GET_MASK:
              this.getMask();
              break;
            case GET_DATA:
              this.getData(cb);
              break;
            case INFLATING:
            case DEFER_EVENT:
              this.flushConsumedBuffers();
              this._loop = false;
              return;
          }
        } while (this._loop);
        this.flushConsumedBuffers();
        if (!this._errored) cb();
      }
      /**
       * Reads the first two bytes of a frame.
       *
       * @param {Function} cb Callback
       * @private
       */
      getInfo(cb) {
        if (this._bufferedBytes < 2) {
          this._loop = false;
          return;
        }
        let buf = this._buffers[this._headIndex];
        if (buf.length > 2) {
          this._bufferedBytes -= 2;
          this._buffers[this._headIndex] = new FastBuffer(
            buf.buffer,
            buf.byteOffset + 2,
            buf.length - 2
          );
        } else {
          buf = this.consume(2);
        }
        if ((buf[0] & 48) !== 0) {
          const error = this.createError(
            RangeError,
            "RSV2 and RSV3 must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_RSV_2_3"
          );
          cb(error);
          return;
        }
        const compressed = (buf[0] & 64) === 64;
        if (compressed && !this._extensions[PerMessageDeflate2.extensionName]) {
          const error = this.createError(
            RangeError,
            "RSV1 must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_RSV_1"
          );
          cb(error);
          return;
        }
        this._fin = (buf[0] & 128) === 128;
        this._opcode = buf[0] & 15;
        this._payloadLength = buf[1] & 127;
        if (this._opcode === 0) {
          if (compressed) {
            const error = this.createError(
              RangeError,
              "RSV1 must be clear",
              true,
              1002,
              "WS_ERR_UNEXPECTED_RSV_1"
            );
            cb(error);
            return;
          }
          if (!this._fragmented) {
            const error = this.createError(
              RangeError,
              "invalid opcode 0",
              true,
              1002,
              "WS_ERR_INVALID_OPCODE"
            );
            cb(error);
            return;
          }
          this._opcode = this._fragmented;
        } else if (this._opcode === 1 || this._opcode === 2) {
          if (this._fragmented) {
            const error = this.createError(
              RangeError,
              `invalid opcode ${this._opcode}`,
              true,
              1002,
              "WS_ERR_INVALID_OPCODE"
            );
            cb(error);
            return;
          }
          this._compressed = compressed;
        } else if (this._opcode > 7 && this._opcode < 11) {
          if (!this._fin) {
            const error = this.createError(
              RangeError,
              "FIN must be set",
              true,
              1002,
              "WS_ERR_EXPECTED_FIN"
            );
            cb(error);
            return;
          }
          if (compressed) {
            const error = this.createError(
              RangeError,
              "RSV1 must be clear",
              true,
              1002,
              "WS_ERR_UNEXPECTED_RSV_1"
            );
            cb(error);
            return;
          }
          if (this._payloadLength > 125 || this._opcode === 8 && this._payloadLength === 1) {
            const error = this.createError(
              RangeError,
              `invalid payload length ${this._payloadLength}`,
              true,
              1002,
              "WS_ERR_INVALID_CONTROL_PAYLOAD_LENGTH"
            );
            cb(error);
            return;
          }
        } else {
          const error = this.createError(
            RangeError,
            `invalid opcode ${this._opcode}`,
            true,
            1002,
            "WS_ERR_INVALID_OPCODE"
          );
          cb(error);
          return;
        }
        if (!this._fin && !this._fragmented) this._fragmented = this._opcode;
        this._masked = (buf[1] & 128) === 128;
        if (this._isServer) {
          if (!this._masked) {
            const error = this.createError(
              RangeError,
              "MASK must be set",
              true,
              1002,
              "WS_ERR_EXPECTED_MASK"
            );
            cb(error);
            return;
          }
        } else if (this._masked) {
          const error = this.createError(
            RangeError,
            "MASK must be clear",
            true,
            1002,
            "WS_ERR_UNEXPECTED_MASK"
          );
          cb(error);
          return;
        }
        if (this._payloadLength === 126) this._state = GET_PAYLOAD_LENGTH_16;
        else if (this._payloadLength === 127) this._state = GET_PAYLOAD_LENGTH_64;
        else this.haveLength(cb);
      }
      /**
       * Gets extended payload length (7+16).
       *
       * @param {Function} cb Callback
       * @private
       */
      getPayloadLength16(cb) {
        if (this._bufferedBytes < 2) {
          this._loop = false;
          return;
        }
        this._payloadLength = this.consume(2).readUInt16BE(0);
        this.haveLength(cb);
      }
      /**
       * Gets extended payload length (7+64).
       *
       * @param {Function} cb Callback
       * @private
       */
      getPayloadLength64(cb) {
        if (this._bufferedBytes < 8) {
          this._loop = false;
          return;
        }
        const buf = this.consume(8);
        const num = buf.readUInt32BE(0);
        if (num > Math.pow(2, 53 - 32) - 1) {
          const error = this.createError(
            RangeError,
            "Unsupported WebSocket frame: payload length > 2^53 - 1",
            false,
            1009,
            "WS_ERR_UNSUPPORTED_DATA_PAYLOAD_LENGTH"
          );
          cb(error);
          return;
        }
        this._payloadLength = num * Math.pow(2, 32) + buf.readUInt32BE(4);
        this.haveLength(cb);
      }
      /**
       * Payload length has been read.
       *
       * @param {Function} cb Callback
       * @private
       */
      haveLength(cb) {
        if (this._payloadLength && this._opcode < 8) {
          this._totalPayloadLength += this._payloadLength;
          if (this._totalPayloadLength > this._maxPayload && this._maxPayload > 0) {
            const error = this.createError(
              RangeError,
              "Max payload size exceeded",
              false,
              1009,
              "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH"
            );
            cb(error);
            return;
          }
        }
        if (this._masked) this._state = GET_MASK;
        else this._state = GET_DATA;
      }
      /**
       * Reads mask bytes.
       *
       * @private
       */
      getMask() {
        if (this._bufferedBytes < 4) {
          this._loop = false;
          return;
        }
        this._mask = this.consume(4);
        this._state = GET_DATA;
      }
      /**
       * Reads data bytes.
       *
       * @param {Function} cb Callback
       * @private
       */
      getData(cb) {
        let data = EMPTY_BUFFER;
        if (this._payloadLength) {
          if (this._bufferedBytes < this._payloadLength) {
            this._loop = false;
            return;
          }
          data = this.consume(this._payloadLength);
          if (this._masked && (this._mask[0] | this._mask[1] | this._mask[2] | this._mask[3]) !== 0) {
            unmask(data, this._mask);
          }
        }
        this._mask = void 0;
        if (this._opcode > 7) {
          this.controlMessage(data, cb);
          return;
        }
        if (this._maxFragments > 0 && ++this._numFragments > this._maxFragments) {
          const error = this.createError(
            RangeError,
            "Too many message fragments",
            false,
            1008,
            "WS_ERR_TOO_MANY_BUFFERED_PARTS"
          );
          cb(error);
          return;
        }
        if (this._compressed) {
          this._state = INFLATING;
          this.decompress(data, cb);
          return;
        }
        if (data.length) {
          this._messageLength = this._totalPayloadLength;
          this._fragments.push(data);
        }
        this.dataMessage(cb);
      }
      /**
       * Decompresses data.
       *
       * @param {Buffer} data Compressed data
       * @param {Function} cb Callback
       * @private
       */
      decompress(data, cb) {
        const perMessageDeflate = this._extensions[PerMessageDeflate2.extensionName];
        perMessageDeflate.decompress(data, this._fin, (err, buf) => {
          if (err) return cb(err);
          if (buf.length) {
            this._messageLength += buf.length;
            if (this._messageLength > this._maxPayload && this._maxPayload > 0) {
              const error = this.createError(
                RangeError,
                "Max payload size exceeded",
                false,
                1009,
                "WS_ERR_UNSUPPORTED_MESSAGE_LENGTH"
              );
              cb(error);
              return;
            }
            this._fragments.push(buf);
          }
          this.dataMessage(cb);
          if (this._state === GET_INFO) this.startLoop(cb);
        });
      }
      /**
       * Handles a data message.
       *
       * @param {Function} cb Callback
       * @private
       */
      dataMessage(cb) {
        if (!this._fin) {
          this._state = GET_INFO;
          return;
        }
        const messageLength = this._messageLength;
        const fragments = this._fragments;
        this._totalPayloadLength = 0;
        this._messageLength = 0;
        this._fragmented = 0;
        this._numFragments = 0;
        this._fragments = [];
        if (this._opcode === 2) {
          let data;
          if (this._binaryType === "nodebuffer") {
            data = concat(fragments, messageLength);
          } else if (this._binaryType === "arraybuffer") {
            data = toArrayBuffer(concat(fragments, messageLength));
          } else if (this._binaryType === "blob") {
            data = new Blob(fragments);
          } else {
            data = fragments;
          }
          if (this._allowSynchronousEvents) {
            this.emit("message", data, true);
            this._state = GET_INFO;
          } else {
            this._state = DEFER_EVENT;
            setImmediate(() => {
              this.emit("message", data, true);
              this._state = GET_INFO;
              this.startLoop(cb);
            });
          }
        } else {
          const buf = concat(fragments, messageLength);
          if (!this._skipUTF8Validation && !isValidUTF8(buf)) {
            const error = this.createError(
              Error,
              "invalid UTF-8 sequence",
              true,
              1007,
              "WS_ERR_INVALID_UTF8"
            );
            cb(error);
            return;
          }
          if (this._state === INFLATING || this._allowSynchronousEvents) {
            this.emit("message", buf, false);
            this._state = GET_INFO;
          } else {
            this._state = DEFER_EVENT;
            setImmediate(() => {
              this.emit("message", buf, false);
              this._state = GET_INFO;
              this.startLoop(cb);
            });
          }
        }
      }
      /**
       * Handles a control message.
       *
       * @param {Buffer} data Data to handle
       * @return {(Error|RangeError|undefined)} A possible error
       * @private
       */
      controlMessage(data, cb) {
        if (this._opcode === 8) {
          if (data.length === 0) {
            this._loop = false;
            this.emit("conclude", 1005, EMPTY_BUFFER);
            this.end();
          } else {
            const code = data.readUInt16BE(0);
            if (!isValidStatusCode(code)) {
              const error = this.createError(
                RangeError,
                `invalid status code ${code}`,
                true,
                1002,
                "WS_ERR_INVALID_CLOSE_CODE"
              );
              cb(error);
              return;
            }
            const buf = new FastBuffer(
              data.buffer,
              data.byteOffset + 2,
              data.length - 2
            );
            if (!this._skipUTF8Validation && !isValidUTF8(buf)) {
              const error = this.createError(
                Error,
                "invalid UTF-8 sequence",
                true,
                1007,
                "WS_ERR_INVALID_UTF8"
              );
              cb(error);
              return;
            }
            this._loop = false;
            this.emit("conclude", code, buf);
            this.end();
          }
          this._state = GET_INFO;
          return;
        }
        if (this._allowSynchronousEvents) {
          this.emit(this._opcode === 9 ? "ping" : "pong", data);
          this._state = GET_INFO;
        } else {
          this._state = DEFER_EVENT;
          setImmediate(() => {
            this.emit(this._opcode === 9 ? "ping" : "pong", data);
            this._state = GET_INFO;
            this.startLoop(cb);
          });
        }
      }
      /**
       * Builds an error object.
       *
       * @param {function(new:Error|RangeError)} ErrorCtor The error constructor
       * @param {String} message The error message
       * @param {Boolean} prefix Specifies whether or not to add a default prefix to
       *     `message`
       * @param {Number} statusCode The status code
       * @param {String} errorCode The exposed error code
       * @return {(Error|RangeError)} The error
       * @private
       */
      createError(ErrorCtor, message, prefix, statusCode, errorCode) {
        this._loop = false;
        this._errored = true;
        const err = new ErrorCtor(
          prefix ? `Invalid WebSocket frame: ${message}` : message
        );
        Error.captureStackTrace(err, this.createError);
        err.code = errorCode;
        err[kStatusCode] = statusCode;
        return err;
      }
    };
    module.exports = Receiver2;
  }
});

// node_modules/ws/lib/sender.js
var require_sender = __commonJS({
  "node_modules/ws/lib/sender.js"(exports, module) {
    "use strict";
    var { Duplex } = __require("stream");
    var { randomFillSync } = __require("crypto");
    var {
      types: { isUint8Array }
    } = __require("util");
    var PerMessageDeflate2 = require_permessage_deflate();
    var { EMPTY_BUFFER, kWebSocket, NOOP } = require_constants();
    var { isBlob, isValidStatusCode } = require_validation();
    var { mask: applyMask, toBuffer } = require_buffer_util();
    var kByteLength = /* @__PURE__ */ Symbol("kByteLength");
    var maskBuffer = Buffer.alloc(4);
    var RANDOM_POOL_SIZE = 8 * 1024;
    var randomPool;
    var randomPoolPointer = RANDOM_POOL_SIZE;
    var DEFAULT = 0;
    var DEFLATING = 1;
    var GET_BLOB_DATA = 2;
    var Sender2 = class _Sender {
      /**
       * Creates a Sender instance.
       *
       * @param {Duplex} socket The connection socket
       * @param {Object} [extensions] An object containing the negotiated extensions
       * @param {Function} [generateMask] The function used to generate the masking
       *     key
       */
      constructor(socket, extensions, generateMask) {
        this._extensions = extensions || {};
        if (generateMask) {
          this._generateMask = generateMask;
          this._maskBuffer = Buffer.alloc(4);
        }
        this._socket = socket;
        this._firstFragment = true;
        this._compress = false;
        this._bufferedBytes = 0;
        this._queue = [];
        this._state = DEFAULT;
        this.onerror = NOOP;
        this[kWebSocket] = void 0;
      }
      /**
       * Frames a piece of data according to the HyBi WebSocket protocol.
       *
       * @param {(Buffer|String)} data The data to frame
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @return {(Buffer|String)[]} The framed data
       * @public
       */
      static frame(data, options) {
        let mask;
        let merge = false;
        let offset = 2;
        let skipMasking = false;
        if (options.mask) {
          mask = options.maskBuffer || maskBuffer;
          if (options.generateMask) {
            options.generateMask(mask);
          } else {
            if (randomPoolPointer === RANDOM_POOL_SIZE) {
              if (randomPool === void 0) {
                randomPool = Buffer.alloc(RANDOM_POOL_SIZE);
              }
              randomFillSync(randomPool, 0, RANDOM_POOL_SIZE);
              randomPoolPointer = 0;
            }
            mask[0] = randomPool[randomPoolPointer++];
            mask[1] = randomPool[randomPoolPointer++];
            mask[2] = randomPool[randomPoolPointer++];
            mask[3] = randomPool[randomPoolPointer++];
          }
          skipMasking = (mask[0] | mask[1] | mask[2] | mask[3]) === 0;
          offset = 6;
        }
        let dataLength;
        if (typeof data === "string") {
          if ((!options.mask || skipMasking) && options[kByteLength] !== void 0) {
            dataLength = options[kByteLength];
          } else {
            data = Buffer.from(data);
            dataLength = data.length;
          }
        } else {
          dataLength = data.length;
          merge = options.mask && options.readOnly && !skipMasking;
        }
        let payloadLength = dataLength;
        if (dataLength >= 65536) {
          offset += 8;
          payloadLength = 127;
        } else if (dataLength > 125) {
          offset += 2;
          payloadLength = 126;
        }
        const target = Buffer.allocUnsafe(merge ? dataLength + offset : offset);
        target[0] = options.fin ? options.opcode | 128 : options.opcode;
        if (options.rsv1) target[0] |= 64;
        target[1] = payloadLength;
        if (payloadLength === 126) {
          target.writeUInt16BE(dataLength, 2);
        } else if (payloadLength === 127) {
          target[2] = target[3] = 0;
          target.writeUIntBE(dataLength, 4, 6);
        }
        if (!options.mask) {
          return dataLength ? [target, data] : [target];
        }
        target[1] |= 128;
        target[offset - 4] = mask[0];
        target[offset - 3] = mask[1];
        target[offset - 2] = mask[2];
        target[offset - 1] = mask[3];
        if (!dataLength) return [target];
        if (skipMasking) return [target, data];
        if (merge) {
          applyMask(data, mask, target, offset, dataLength);
          return [target];
        }
        applyMask(data, mask, data, 0, dataLength);
        return [target, data];
      }
      /**
       * Sends a close message to the other peer.
       *
       * @param {Number} [code] The status code component of the body
       * @param {(String|Buffer)} [data] The message component of the body
       * @param {Boolean} [mask=false] Specifies whether or not to mask the message
       * @param {Function} [cb] Callback
       * @public
       */
      close(code, data, mask, cb) {
        let buf;
        if (code === void 0) {
          buf = EMPTY_BUFFER;
        } else if (typeof code !== "number" || !isValidStatusCode(code)) {
          throw new TypeError("First argument must be a valid error code number");
        } else if (data === void 0 || !data.length) {
          buf = Buffer.allocUnsafe(2);
          buf.writeUInt16BE(code, 0);
        } else {
          const length = Buffer.byteLength(data);
          if (length > 123) {
            throw new RangeError("The message must not be greater than 123 bytes");
          }
          buf = Buffer.allocUnsafe(2 + length);
          buf.writeUInt16BE(code, 0);
          if (typeof data === "string") {
            buf.write(data, 2);
          } else if (isUint8Array(data)) {
            buf.set(data, 2);
          } else {
            throw new TypeError("Second argument must be a string or a Uint8Array");
          }
        }
        const options = {
          [kByteLength]: buf.length,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 8,
          readOnly: false,
          rsv1: false
        };
        if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, buf, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(buf, options), cb);
        }
      }
      /**
       * Sends a ping message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Boolean} [mask=false] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback
       * @public
       */
      ping(data, mask, cb) {
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (byteLength > 125) {
          throw new RangeError("The data size must not be greater than 125 bytes");
        }
        const options = {
          [kByteLength]: byteLength,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 9,
          readOnly,
          rsv1: false
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, false, options, cb]);
          } else {
            this.getBlobData(data, false, options, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(data, options), cb);
        }
      }
      /**
       * Sends a pong message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Boolean} [mask=false] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback
       * @public
       */
      pong(data, mask, cb) {
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (byteLength > 125) {
          throw new RangeError("The data size must not be greater than 125 bytes");
        }
        const options = {
          [kByteLength]: byteLength,
          fin: true,
          generateMask: this._generateMask,
          mask,
          maskBuffer: this._maskBuffer,
          opcode: 10,
          readOnly,
          rsv1: false
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, false, options, cb]);
          } else {
            this.getBlobData(data, false, options, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, false, options, cb]);
        } else {
          this.sendFrame(_Sender.frame(data, options), cb);
        }
      }
      /**
       * Sends a data message to the other peer.
       *
       * @param {*} data The message to send
       * @param {Object} options Options object
       * @param {Boolean} [options.binary=false] Specifies whether `data` is binary
       *     or text
       * @param {Boolean} [options.compress=false] Specifies whether or not to
       *     compress `data`
       * @param {Boolean} [options.fin=false] Specifies whether the fragment is the
       *     last one
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Function} [cb] Callback
       * @public
       */
      send(data, options, cb) {
        const perMessageDeflate = this._extensions[PerMessageDeflate2.extensionName];
        let opcode = options.binary ? 2 : 1;
        let rsv1 = options.compress;
        let byteLength;
        let readOnly;
        if (typeof data === "string") {
          byteLength = Buffer.byteLength(data);
          readOnly = false;
        } else if (isBlob(data)) {
          byteLength = data.size;
          readOnly = false;
        } else {
          data = toBuffer(data);
          byteLength = data.length;
          readOnly = toBuffer.readOnly;
        }
        if (this._firstFragment) {
          this._firstFragment = false;
          if (rsv1 && perMessageDeflate && perMessageDeflate.params[perMessageDeflate._isServer ? "server_no_context_takeover" : "client_no_context_takeover"]) {
            rsv1 = byteLength >= perMessageDeflate._threshold;
          }
          this._compress = rsv1;
        } else {
          rsv1 = false;
          opcode = 0;
        }
        if (options.fin) this._firstFragment = true;
        const opts = {
          [kByteLength]: byteLength,
          fin: options.fin,
          generateMask: this._generateMask,
          mask: options.mask,
          maskBuffer: this._maskBuffer,
          opcode,
          readOnly,
          rsv1
        };
        if (isBlob(data)) {
          if (this._state !== DEFAULT) {
            this.enqueue([this.getBlobData, data, this._compress, opts, cb]);
          } else {
            this.getBlobData(data, this._compress, opts, cb);
          }
        } else if (this._state !== DEFAULT) {
          this.enqueue([this.dispatch, data, this._compress, opts, cb]);
        } else {
          this.dispatch(data, this._compress, opts, cb);
        }
      }
      /**
       * Gets the contents of a blob as binary data.
       *
       * @param {Blob} blob The blob
       * @param {Boolean} [compress=false] Specifies whether or not to compress
       *     the data
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @param {Function} [cb] Callback
       * @private
       */
      getBlobData(blob, compress, options, cb) {
        this._bufferedBytes += options[kByteLength];
        this._state = GET_BLOB_DATA;
        blob.arrayBuffer().then((arrayBuffer) => {
          if (this._socket.destroyed) {
            const err = new Error(
              "The socket was closed while the blob was being read"
            );
            process.nextTick(callCallbacks, this, err, cb);
            return;
          }
          this._bufferedBytes -= options[kByteLength];
          const data = toBuffer(arrayBuffer);
          if (!compress) {
            this._state = DEFAULT;
            this.sendFrame(_Sender.frame(data, options), cb);
            this.dequeue();
          } else {
            this.dispatch(data, compress, options, cb);
          }
        }).catch((err) => {
          process.nextTick(onError, this, err, cb);
        });
      }
      /**
       * Dispatches a message.
       *
       * @param {(Buffer|String)} data The message to send
       * @param {Boolean} [compress=false] Specifies whether or not to compress
       *     `data`
       * @param {Object} options Options object
       * @param {Boolean} [options.fin=false] Specifies whether or not to set the
       *     FIN bit
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Boolean} [options.mask=false] Specifies whether or not to mask
       *     `data`
       * @param {Buffer} [options.maskBuffer] The buffer used to store the masking
       *     key
       * @param {Number} options.opcode The opcode
       * @param {Boolean} [options.readOnly=false] Specifies whether `data` can be
       *     modified
       * @param {Boolean} [options.rsv1=false] Specifies whether or not to set the
       *     RSV1 bit
       * @param {Function} [cb] Callback
       * @private
       */
      dispatch(data, compress, options, cb) {
        if (!compress) {
          this.sendFrame(_Sender.frame(data, options), cb);
          return;
        }
        const perMessageDeflate = this._extensions[PerMessageDeflate2.extensionName];
        this._bufferedBytes += options[kByteLength];
        this._state = DEFLATING;
        perMessageDeflate.compress(data, options.fin, (_, buf) => {
          if (this._socket.destroyed) {
            const err = new Error(
              "The socket was closed while data was being compressed"
            );
            callCallbacks(this, err, cb);
            return;
          }
          this._bufferedBytes -= options[kByteLength];
          this._state = DEFAULT;
          options.readOnly = false;
          this.sendFrame(_Sender.frame(buf, options), cb);
          this.dequeue();
        });
      }
      /**
       * Executes queued send operations.
       *
       * @private
       */
      dequeue() {
        while (this._state === DEFAULT && this._queue.length) {
          const params = this._queue.shift();
          this._bufferedBytes -= params[3][kByteLength];
          Reflect.apply(params[0], this, params.slice(1));
        }
      }
      /**
       * Enqueues a send operation.
       *
       * @param {Array} params Send operation parameters.
       * @private
       */
      enqueue(params) {
        this._bufferedBytes += params[3][kByteLength];
        this._queue.push(params);
      }
      /**
       * Sends a frame.
       *
       * @param {(Buffer | String)[]} list The frame to send
       * @param {Function} [cb] Callback
       * @private
       */
      sendFrame(list, cb) {
        if (list.length === 2) {
          this._socket.cork();
          this._socket.write(list[0]);
          this._socket.write(list[1], cb);
          this._socket.uncork();
        } else {
          this._socket.write(list[0], cb);
        }
      }
    };
    module.exports = Sender2;
    function callCallbacks(sender, err, cb) {
      if (typeof cb === "function") cb(err);
      for (let i = 0; i < sender._queue.length; i++) {
        const params = sender._queue[i];
        const callback = params[params.length - 1];
        if (typeof callback === "function") callback(err);
      }
    }
    function onError(sender, err, cb) {
      callCallbacks(sender, err, cb);
      sender.onerror(err);
    }
  }
});

// node_modules/ws/lib/event-target.js
var require_event_target = __commonJS({
  "node_modules/ws/lib/event-target.js"(exports, module) {
    "use strict";
    var { kForOnEventAttribute, kListener } = require_constants();
    var kCode = /* @__PURE__ */ Symbol("kCode");
    var kData = /* @__PURE__ */ Symbol("kData");
    var kError = /* @__PURE__ */ Symbol("kError");
    var kMessage = /* @__PURE__ */ Symbol("kMessage");
    var kReason = /* @__PURE__ */ Symbol("kReason");
    var kTarget = /* @__PURE__ */ Symbol("kTarget");
    var kType = /* @__PURE__ */ Symbol("kType");
    var kWasClean = /* @__PURE__ */ Symbol("kWasClean");
    var Event = class {
      /**
       * Create a new `Event`.
       *
       * @param {String} type The name of the event
       * @throws {TypeError} If the `type` argument is not specified
       */
      constructor(type) {
        this[kTarget] = null;
        this[kType] = type;
      }
      /**
       * @type {*}
       */
      get target() {
        return this[kTarget];
      }
      /**
       * @type {String}
       */
      get type() {
        return this[kType];
      }
    };
    Object.defineProperty(Event.prototype, "target", { enumerable: true });
    Object.defineProperty(Event.prototype, "type", { enumerable: true });
    var CloseEvent = class extends Event {
      /**
       * Create a new `CloseEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {Number} [options.code=0] The status code explaining why the
       *     connection was closed
       * @param {String} [options.reason=''] A human-readable string explaining why
       *     the connection was closed
       * @param {Boolean} [options.wasClean=false] Indicates whether or not the
       *     connection was cleanly closed
       */
      constructor(type, options = {}) {
        super(type);
        this[kCode] = options.code === void 0 ? 0 : options.code;
        this[kReason] = options.reason === void 0 ? "" : options.reason;
        this[kWasClean] = options.wasClean === void 0 ? false : options.wasClean;
      }
      /**
       * @type {Number}
       */
      get code() {
        return this[kCode];
      }
      /**
       * @type {String}
       */
      get reason() {
        return this[kReason];
      }
      /**
       * @type {Boolean}
       */
      get wasClean() {
        return this[kWasClean];
      }
    };
    Object.defineProperty(CloseEvent.prototype, "code", { enumerable: true });
    Object.defineProperty(CloseEvent.prototype, "reason", { enumerable: true });
    Object.defineProperty(CloseEvent.prototype, "wasClean", { enumerable: true });
    var ErrorEvent = class extends Event {
      /**
       * Create a new `ErrorEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {*} [options.error=null] The error that generated this event
       * @param {String} [options.message=''] The error message
       */
      constructor(type, options = {}) {
        super(type);
        this[kError] = options.error === void 0 ? null : options.error;
        this[kMessage] = options.message === void 0 ? "" : options.message;
      }
      /**
       * @type {*}
       */
      get error() {
        return this[kError];
      }
      /**
       * @type {String}
       */
      get message() {
        return this[kMessage];
      }
    };
    Object.defineProperty(ErrorEvent.prototype, "error", { enumerable: true });
    Object.defineProperty(ErrorEvent.prototype, "message", { enumerable: true });
    var MessageEvent = class extends Event {
      /**
       * Create a new `MessageEvent`.
       *
       * @param {String} type The name of the event
       * @param {Object} [options] A dictionary object that allows for setting
       *     attributes via object members of the same name
       * @param {*} [options.data=null] The message content
       */
      constructor(type, options = {}) {
        super(type);
        this[kData] = options.data === void 0 ? null : options.data;
      }
      /**
       * @type {*}
       */
      get data() {
        return this[kData];
      }
    };
    Object.defineProperty(MessageEvent.prototype, "data", { enumerable: true });
    var EventTarget = {
      /**
       * Register an event listener.
       *
       * @param {String} type A string representing the event type to listen for
       * @param {(Function|Object)} handler The listener to add
       * @param {Object} [options] An options object specifies characteristics about
       *     the event listener
       * @param {Boolean} [options.once=false] A `Boolean` indicating that the
       *     listener should be invoked at most once after being added. If `true`,
       *     the listener would be automatically removed when invoked.
       * @public
       */
      addEventListener(type, handler, options = {}) {
        for (const listener of this.listeners(type)) {
          if (!options[kForOnEventAttribute] && listener[kListener] === handler && !listener[kForOnEventAttribute]) {
            return;
          }
        }
        let wrapper;
        if (type === "message") {
          wrapper = function onMessage(data, isBinary) {
            const event = new MessageEvent("message", {
              data: isBinary ? data : data.toString()
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "close") {
          wrapper = function onClose(code, message) {
            const event = new CloseEvent("close", {
              code,
              reason: message.toString(),
              wasClean: this._closeFrameReceived && this._closeFrameSent
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "error") {
          wrapper = function onError(error) {
            const event = new ErrorEvent("error", {
              error,
              message: error.message
            });
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else if (type === "open") {
          wrapper = function onOpen() {
            const event = new Event("open");
            event[kTarget] = this;
            callListener(handler, this, event);
          };
        } else {
          return;
        }
        wrapper[kForOnEventAttribute] = !!options[kForOnEventAttribute];
        wrapper[kListener] = handler;
        if (options.once) {
          this.once(type, wrapper);
        } else {
          this.on(type, wrapper);
        }
      },
      /**
       * Remove an event listener.
       *
       * @param {String} type A string representing the event type to remove
       * @param {(Function|Object)} handler The listener to remove
       * @public
       */
      removeEventListener(type, handler) {
        for (const listener of this.listeners(type)) {
          if (listener[kListener] === handler && !listener[kForOnEventAttribute]) {
            this.removeListener(type, listener);
            break;
          }
        }
      }
    };
    module.exports = {
      CloseEvent,
      ErrorEvent,
      Event,
      EventTarget,
      MessageEvent
    };
    function callListener(listener, thisArg, event) {
      if (typeof listener === "object" && listener.handleEvent) {
        listener.handleEvent.call(listener, event);
      } else {
        listener.call(thisArg, event);
      }
    }
  }
});

// node_modules/ws/lib/extension.js
var require_extension = __commonJS({
  "node_modules/ws/lib/extension.js"(exports, module) {
    "use strict";
    var { tokenChars } = require_validation();
    function push(dest, name, elem) {
      if (dest[name] === void 0) dest[name] = [elem];
      else dest[name].push(elem);
    }
    function parse(header) {
      const offers = /* @__PURE__ */ Object.create(null);
      let params = /* @__PURE__ */ Object.create(null);
      let mustUnescape = false;
      let isEscaping = false;
      let inQuotes = false;
      let extensionName;
      let paramName;
      let start = -1;
      let code = -1;
      let end = -1;
      let i = 0;
      for (; i < header.length; i++) {
        code = header.charCodeAt(i);
        if (extensionName === void 0) {
          if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (i !== 0 && (code === 32 || code === 9)) {
            if (end === -1 && start !== -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            const name = header.slice(start, end);
            if (code === 44) {
              push(offers, name, params);
              params = /* @__PURE__ */ Object.create(null);
            } else {
              extensionName = name;
            }
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        } else if (paramName === void 0) {
          if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (code === 32 || code === 9) {
            if (end === -1 && start !== -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            push(params, header.slice(start, end), true);
            if (code === 44) {
              push(offers, extensionName, params);
              params = /* @__PURE__ */ Object.create(null);
              extensionName = void 0;
            }
            start = end = -1;
          } else if (code === 61 && start !== -1 && end === -1) {
            paramName = header.slice(start, i);
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        } else {
          if (isEscaping) {
            if (tokenChars[code] !== 1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (start === -1) start = i;
            else if (!mustUnescape) mustUnescape = true;
            isEscaping = false;
          } else if (inQuotes) {
            if (tokenChars[code] === 1) {
              if (start === -1) start = i;
            } else if (code === 34 && start !== -1) {
              inQuotes = false;
              end = i;
            } else if (code === 92) {
              isEscaping = true;
            } else {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
          } else if (code === 34 && header.charCodeAt(i - 1) === 61) {
            inQuotes = true;
          } else if (end === -1 && tokenChars[code] === 1) {
            if (start === -1) start = i;
          } else if (start !== -1 && (code === 32 || code === 9)) {
            if (end === -1) end = i;
          } else if (code === 59 || code === 44) {
            if (start === -1) {
              throw new SyntaxError(`Unexpected character at index ${i}`);
            }
            if (end === -1) end = i;
            let value = header.slice(start, end);
            if (mustUnescape) {
              value = value.replace(/\\/g, "");
              mustUnescape = false;
            }
            push(params, paramName, value);
            if (code === 44) {
              push(offers, extensionName, params);
              params = /* @__PURE__ */ Object.create(null);
              extensionName = void 0;
            }
            paramName = void 0;
            start = end = -1;
          } else {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
        }
      }
      if (start === -1 || inQuotes || code === 32 || code === 9) {
        throw new SyntaxError("Unexpected end of input");
      }
      if (end === -1) end = i;
      const token = header.slice(start, end);
      if (extensionName === void 0) {
        push(offers, token, params);
      } else {
        if (paramName === void 0) {
          push(params, token, true);
        } else if (mustUnescape) {
          push(params, paramName, token.replace(/\\/g, ""));
        } else {
          push(params, paramName, token);
        }
        push(offers, extensionName, params);
      }
      return offers;
    }
    function format(extensions) {
      return Object.keys(extensions).map((extension2) => {
        let configurations = extensions[extension2];
        if (!Array.isArray(configurations)) configurations = [configurations];
        return configurations.map((params) => {
          return [extension2].concat(
            Object.keys(params).map((k) => {
              let values = params[k];
              if (!Array.isArray(values)) values = [values];
              return values.map((v) => v === true ? k : `${k}=${v}`).join("; ");
            })
          ).join("; ");
        }).join(", ");
      }).join(", ");
    }
    module.exports = { format, parse };
  }
});

// node_modules/ws/lib/websocket.js
var require_websocket = __commonJS({
  "node_modules/ws/lib/websocket.js"(exports, module) {
    "use strict";
    var EventEmitter = __require("events");
    var https = __require("https");
    var http2 = __require("http");
    var net = __require("net");
    var querystring = __require("querystring");
    var tls = __require("tls");
    var { randomBytes: randomBytes2, createHash } = __require("crypto");
    var { Duplex, Readable } = __require("stream");
    var { URL: URL2 } = __require("url");
    var PerMessageDeflate2 = require_permessage_deflate();
    var Receiver2 = require_receiver();
    var Sender2 = require_sender();
    var { isBlob } = require_validation();
    var {
      BINARY_TYPES,
      CLOSE_TIMEOUT,
      EMPTY_BUFFER,
      GUID,
      kForOnEventAttribute,
      kListener,
      kStatusCode,
      kWebSocket,
      NOOP
    } = require_constants();
    var {
      EventTarget: { addEventListener, removeEventListener }
    } = require_event_target();
    var { format, parse } = require_extension();
    var { toBuffer } = require_buffer_util();
    var kAborted = /* @__PURE__ */ Symbol("kAborted");
    var protocolVersions = [8, 13];
    var readyStates = ["CONNECTING", "OPEN", "CLOSING", "CLOSED"];
    var subprotocolRegex = /^[!#$%&'*+\-.0-9A-Z^_`|a-z~]+$/;
    var WebSocket2 = class _WebSocket extends EventEmitter {
      /**
       * Create a new `WebSocket`.
       *
       * @param {(String|URL)} address The URL to which to connect
       * @param {(String|String[])} [protocols] The subprotocols
       * @param {Object} [options] Connection options
       */
      constructor(address, protocols, options) {
        super();
        this._binaryType = BINARY_TYPES[0];
        this._closeCode = 1006;
        this._closeFrameReceived = false;
        this._closeFrameSent = false;
        this._closeMessage = EMPTY_BUFFER;
        this._closeTimer = null;
        this._errorEmitted = false;
        this._extensions = {};
        this._paused = false;
        this._protocol = "";
        this._readyState = _WebSocket.CONNECTING;
        this._receiver = null;
        this._sender = null;
        this._socket = null;
        if (address !== null) {
          this._bufferedAmount = 0;
          this._isServer = false;
          this._redirects = 0;
          if (protocols === void 0) {
            if (!options || options.protocols === void 0) {
              protocols = [];
            } else if (Array.isArray(options.protocols)) {
              protocols = options.protocols;
            } else {
              protocols = [options.protocols];
            }
          } else if (!Array.isArray(protocols)) {
            if (typeof protocols === "object" && protocols !== null) {
              options = protocols;
              if (options.protocols === void 0) {
                protocols = [];
              } else if (Array.isArray(options.protocols)) {
                protocols = options.protocols;
              } else {
                protocols = [options.protocols];
              }
            } else {
              protocols = [protocols];
            }
          }
          options = initAsClient(this, address, protocols, options);
        } else {
          this._isServer = true;
        }
        if (options.autoPong) {
          this._autoPong = true;
          this._autoPongComplete = () => autoPongComplete(this);
          this._pendingAutoPongs = 0;
          this._maxPendingAutoPongs = options.maxPendingAutoPongs | 0;
        }
        this._closeTimeout = options.closeTimeout;
      }
      /**
       * For historical reasons, the custom "nodebuffer" type is used by the default
       * instead of "blob".
       *
       * @type {String}
       */
      get binaryType() {
        return this._binaryType;
      }
      set binaryType(type) {
        if (!BINARY_TYPES.includes(type)) return;
        this._binaryType = type;
        if (this._receiver) this._receiver._binaryType = type;
      }
      /**
       * @type {Number}
       */
      get bufferedAmount() {
        if (!this._socket) return this._bufferedAmount;
        return this._socket._writableState.length + this._sender._bufferedBytes;
      }
      /**
       * @type {String}
       */
      get extensions() {
        return Object.keys(this._extensions).join();
      }
      /**
       * @type {Boolean}
       */
      get isPaused() {
        return this._paused;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onclose() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onerror() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onopen() {
        return null;
      }
      /**
       * @type {Function}
       */
      /* istanbul ignore next */
      get onmessage() {
        return null;
      }
      /**
       * @type {String}
       */
      get protocol() {
        return this._protocol;
      }
      /**
       * @type {Number}
       */
      get readyState() {
        return this._readyState;
      }
      /**
       * @type {String}
       */
      get url() {
        return this._url;
      }
      /**
       * Set up the socket and the internal resources.
       *
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Object} options Options object
       * @param {Boolean} [options.allowSynchronousEvents=false] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {Function} [options.generateMask] The function used to generate the
       *     masking key
       * @param {Number} [options.maxBufferedChunks=0] The maximum number of
       *     buffered data chunks
       * @param {Number} [options.maxFragments=0] The maximum number of message
       *     fragments
       * @param {Number} [options.maxPayload=0] The maximum allowed message size
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       * @private
       */
      setSocket(socket, head, options) {
        const receiver = new Receiver2({
          allowSynchronousEvents: options.allowSynchronousEvents,
          binaryType: this.binaryType,
          extensions: this._extensions,
          isServer: this._isServer,
          maxBufferedChunks: options.maxBufferedChunks,
          maxFragments: options.maxFragments,
          maxPayload: options.maxPayload,
          skipUTF8Validation: options.skipUTF8Validation
        });
        const sender = new Sender2(socket, this._extensions, options.generateMask);
        this._receiver = receiver;
        this._sender = sender;
        this._socket = socket;
        receiver[kWebSocket] = this;
        sender[kWebSocket] = this;
        socket[kWebSocket] = this;
        receiver.on("conclude", receiverOnConclude);
        receiver.on("drain", receiverOnDrain);
        receiver.on("error", receiverOnError);
        receiver.on("message", receiverOnMessage);
        receiver.on("ping", receiverOnPing);
        receiver.on("pong", receiverOnPong);
        sender.onerror = senderOnError;
        if (socket.setTimeout) socket.setTimeout(0);
        if (socket.setNoDelay) socket.setNoDelay();
        if (head.length > 0) socket.unshift(head);
        socket.on("close", socketOnClose);
        socket.on("data", socketOnData);
        socket.on("end", socketOnEnd);
        socket.on("error", socketOnError);
        this._readyState = _WebSocket.OPEN;
        this.emit("open");
      }
      /**
       * Emit the `'close'` event.
       *
       * @private
       */
      emitClose() {
        if (!this._socket) {
          this._readyState = _WebSocket.CLOSED;
          this.emit("close", this._closeCode, this._closeMessage);
          return;
        }
        if (this._extensions[PerMessageDeflate2.extensionName]) {
          this._extensions[PerMessageDeflate2.extensionName].cleanup();
        }
        this._receiver.removeAllListeners();
        this._readyState = _WebSocket.CLOSED;
        this.emit("close", this._closeCode, this._closeMessage);
      }
      /**
       * Start a closing handshake.
       *
       *          +----------+   +-----------+   +----------+
       *     - - -|ws.close()|-->|close frame|-->|ws.close()|- - -
       *    |     +----------+   +-----------+   +----------+     |
       *          +----------+   +-----------+         |
       * CLOSING  |ws.close()|<--|close frame|<--+-----+       CLOSING
       *          +----------+   +-----------+   |
       *    |           |                        |   +---+        |
       *                +------------------------+-->|fin| - - - -
       *    |         +---+                      |   +---+
       *     - - - - -|fin|<---------------------+
       *              +---+
       *
       * @param {Number} [code] Status code explaining why the connection is closing
       * @param {(String|Buffer)} [data] The reason why the connection is
       *     closing
       * @public
       */
      close(code, data) {
        if (this.readyState === _WebSocket.CLOSED) return;
        if (this.readyState === _WebSocket.CONNECTING) {
          const msg = "WebSocket was closed before the connection was established";
          abortHandshake(this, this._req, msg);
          return;
        }
        if (this.readyState === _WebSocket.CLOSING) {
          if (this._closeFrameSent && (this._closeFrameReceived || this._receiver._writableState.errorEmitted)) {
            this._socket.end();
          }
          return;
        }
        this._sender.close(code, data, !this._isServer, (err) => {
          if (err) return;
          this._closeFrameSent = true;
          if (this._closeFrameReceived || this._receiver._writableState.errorEmitted) {
            this._socket.end();
          }
        });
        this._readyState = _WebSocket.CLOSING;
        setCloseTimer(this);
      }
      /**
       * Pause the socket.
       *
       * @public
       */
      pause() {
        if (this.readyState === _WebSocket.CONNECTING || this.readyState === _WebSocket.CLOSED) {
          return;
        }
        this._paused = true;
        this._socket.pause();
      }
      /**
       * Send a ping.
       *
       * @param {*} [data] The data to send
       * @param {Boolean} [mask] Indicates whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when the ping is sent
       * @public
       */
      ping(data, mask, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof data === "function") {
          cb = data;
          data = mask = void 0;
        } else if (typeof mask === "function") {
          cb = mask;
          mask = void 0;
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        if (mask === void 0) mask = !this._isServer;
        this._sender.ping(data || EMPTY_BUFFER, mask, cb);
      }
      /**
       * Send a pong.
       *
       * @param {*} [data] The data to send
       * @param {Boolean} [mask] Indicates whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when the pong is sent
       * @public
       */
      pong(data, mask, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof data === "function") {
          cb = data;
          data = mask = void 0;
        } else if (typeof mask === "function") {
          cb = mask;
          mask = void 0;
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        if (mask === void 0) mask = !this._isServer;
        this._sender.pong(data || EMPTY_BUFFER, mask, cb);
      }
      /**
       * Resume the socket.
       *
       * @public
       */
      resume() {
        if (this.readyState === _WebSocket.CONNECTING || this.readyState === _WebSocket.CLOSED) {
          return;
        }
        this._paused = false;
        if (!this._receiver._writableState.needDrain) this._socket.resume();
      }
      /**
       * Send a data message.
       *
       * @param {*} data The message to send
       * @param {Object} [options] Options object
       * @param {Boolean} [options.binary] Specifies whether `data` is binary or
       *     text
       * @param {Boolean} [options.compress] Specifies whether or not to compress
       *     `data`
       * @param {Boolean} [options.fin=true] Specifies whether the fragment is the
       *     last one
       * @param {Boolean} [options.mask] Specifies whether or not to mask `data`
       * @param {Function} [cb] Callback which is executed when data is written out
       * @public
       */
      send(data, options, cb) {
        if (this.readyState === _WebSocket.CONNECTING) {
          throw new Error("WebSocket is not open: readyState 0 (CONNECTING)");
        }
        if (typeof options === "function") {
          cb = options;
          options = {};
        }
        if (typeof data === "number") data = data.toString();
        if (this.readyState !== _WebSocket.OPEN) {
          sendAfterClose(this, data, cb);
          return;
        }
        const opts = {
          binary: typeof data !== "string",
          mask: !this._isServer,
          compress: true,
          fin: true,
          ...options
        };
        if (!this._extensions[PerMessageDeflate2.extensionName]) {
          opts.compress = false;
        }
        this._sender.send(data || EMPTY_BUFFER, opts, cb);
      }
      /**
       * Forcibly close the connection.
       *
       * @public
       */
      terminate() {
        if (this.readyState === _WebSocket.CLOSED) return;
        if (this.readyState === _WebSocket.CONNECTING) {
          const msg = "WebSocket was closed before the connection was established";
          abortHandshake(this, this._req, msg);
          return;
        }
        if (this._socket) {
          this._readyState = _WebSocket.CLOSING;
          this._socket.destroy();
        }
      }
    };
    Object.defineProperty(WebSocket2, "CONNECTING", {
      enumerable: true,
      value: readyStates.indexOf("CONNECTING")
    });
    Object.defineProperty(WebSocket2.prototype, "CONNECTING", {
      enumerable: true,
      value: readyStates.indexOf("CONNECTING")
    });
    Object.defineProperty(WebSocket2, "OPEN", {
      enumerable: true,
      value: readyStates.indexOf("OPEN")
    });
    Object.defineProperty(WebSocket2.prototype, "OPEN", {
      enumerable: true,
      value: readyStates.indexOf("OPEN")
    });
    Object.defineProperty(WebSocket2, "CLOSING", {
      enumerable: true,
      value: readyStates.indexOf("CLOSING")
    });
    Object.defineProperty(WebSocket2.prototype, "CLOSING", {
      enumerable: true,
      value: readyStates.indexOf("CLOSING")
    });
    Object.defineProperty(WebSocket2, "CLOSED", {
      enumerable: true,
      value: readyStates.indexOf("CLOSED")
    });
    Object.defineProperty(WebSocket2.prototype, "CLOSED", {
      enumerable: true,
      value: readyStates.indexOf("CLOSED")
    });
    [
      "binaryType",
      "bufferedAmount",
      "extensions",
      "isPaused",
      "protocol",
      "readyState",
      "url"
    ].forEach((property) => {
      Object.defineProperty(WebSocket2.prototype, property, { enumerable: true });
    });
    ["open", "error", "close", "message"].forEach((method) => {
      Object.defineProperty(WebSocket2.prototype, `on${method}`, {
        enumerable: true,
        get() {
          for (const listener of this.listeners(method)) {
            if (listener[kForOnEventAttribute]) return listener[kListener];
          }
          return null;
        },
        set(handler) {
          for (const listener of this.listeners(method)) {
            if (listener[kForOnEventAttribute]) {
              this.removeListener(method, listener);
              break;
            }
          }
          if (typeof handler !== "function") return;
          this.addEventListener(method, handler, {
            [kForOnEventAttribute]: true
          });
        }
      });
    });
    WebSocket2.prototype.addEventListener = addEventListener;
    WebSocket2.prototype.removeEventListener = removeEventListener;
    module.exports = WebSocket2;
    function initAsClient(websocket, address, protocols, options) {
      const opts = {
        allowSynchronousEvents: true,
        autoPong: true,
        closeTimeout: CLOSE_TIMEOUT,
        protocolVersion: protocolVersions[1],
        maxBufferedChunks: 256 * 1024,
        maxFragments: 16 * 1024,
        maxPayload: 100 * 1024 * 1024,
        maxPendingAutoPongs: 60,
        skipUTF8Validation: false,
        perMessageDeflate: true,
        followRedirects: false,
        maxRedirects: 10,
        ...options,
        socketPath: void 0,
        hostname: void 0,
        protocol: void 0,
        protocols: void 0,
        timeout: void 0,
        method: "GET",
        host: void 0,
        path: void 0,
        port: void 0
      };
      if (!protocolVersions.includes(opts.protocolVersion)) {
        throw new RangeError(
          `Unsupported protocol version: ${opts.protocolVersion} (supported versions: ${protocolVersions.join(", ")})`
        );
      }
      let parsedUrl;
      if (address instanceof URL2) {
        parsedUrl = address;
      } else {
        try {
          parsedUrl = new URL2(address);
        } catch {
          throw new SyntaxError(`Invalid URL: ${address}`);
        }
      }
      if (parsedUrl.protocol === "http:" || parsedUrl.protocol === "https:") {
        parsedUrl = new URL2(parsedUrl);
        parsedUrl.protocol = parsedUrl.protocol === "http:" ? "ws:" : "wss:";
      }
      websocket._url = parsedUrl.href;
      const isSecure = parsedUrl.protocol === "wss:";
      const isIpcUrl = parsedUrl.protocol === "ws+unix:";
      let invalidUrlMessage;
      if (parsedUrl.protocol !== "ws:" && !isSecure && !isIpcUrl) {
        invalidUrlMessage = `The URL's protocol must be one of "ws:", "wss:", "http:", "https:", or "ws+unix:"`;
      } else if (isIpcUrl && !parsedUrl.pathname) {
        invalidUrlMessage = "The URL's pathname is empty";
      } else if (parsedUrl.hash) {
        invalidUrlMessage = "The URL contains a fragment identifier";
      }
      if (invalidUrlMessage) {
        const err = new SyntaxError(invalidUrlMessage);
        if (websocket._redirects === 0) {
          throw err;
        } else {
          emitErrorAndClose(websocket, err);
          return;
        }
      }
      const defaultPort = isSecure ? 443 : 80;
      const key = randomBytes2(16).toString("base64");
      const request = isSecure ? https.request : http2.request;
      const protocolSet = /* @__PURE__ */ new Set();
      let perMessageDeflate;
      opts.createConnection = opts.createConnection || (isSecure ? tlsConnect : netConnect);
      opts.defaultPort = opts.defaultPort || defaultPort;
      opts.port = parsedUrl.port || defaultPort;
      opts.host = parsedUrl.hostname.startsWith("[") ? parsedUrl.hostname.slice(1, -1) : parsedUrl.hostname;
      opts.headers = {
        ...opts.headers,
        "Sec-WebSocket-Version": opts.protocolVersion,
        "Sec-WebSocket-Key": key,
        Connection: "Upgrade",
        Upgrade: "websocket"
      };
      opts.path = parsedUrl.pathname + parsedUrl.search;
      opts.timeout = opts.handshakeTimeout;
      if (opts.perMessageDeflate) {
        perMessageDeflate = new PerMessageDeflate2({
          ...opts.perMessageDeflate,
          isServer: false,
          maxPayload: opts.maxPayload
        });
        opts.headers["Sec-WebSocket-Extensions"] = format({
          [PerMessageDeflate2.extensionName]: perMessageDeflate.offer()
        });
      }
      if (protocols.length) {
        for (const protocol of protocols) {
          if (typeof protocol !== "string" || !subprotocolRegex.test(protocol) || protocolSet.has(protocol)) {
            throw new SyntaxError(
              "An invalid or duplicated subprotocol was specified"
            );
          }
          protocolSet.add(protocol);
        }
        opts.headers["Sec-WebSocket-Protocol"] = protocols.join(",");
      }
      if (opts.origin) {
        if (opts.protocolVersion < 13) {
          opts.headers["Sec-WebSocket-Origin"] = opts.origin;
        } else {
          opts.headers.Origin = opts.origin;
        }
      }
      if (parsedUrl.username || parsedUrl.password) {
        const username = querystring.unescape(parsedUrl.username);
        const password = querystring.unescape(parsedUrl.password);
        opts.auth = `${username}:${password}`;
      }
      if (isIpcUrl) {
        const i = opts.path.indexOf(":");
        if (i === -1) {
          opts.socketPath = opts.path;
          opts.path = "";
        } else {
          opts.socketPath = opts.path.slice(0, i);
          opts.path = opts.path.slice(i + 1);
        }
      }
      let req;
      if (opts.followRedirects) {
        if (websocket._redirects === 0) {
          websocket._originalIpc = isIpcUrl;
          websocket._originalSecure = isSecure;
          websocket._originalHostOrSocketPath = isIpcUrl ? opts.socketPath : parsedUrl.host;
          const headers = options && options.headers;
          options = { ...options, headers: {} };
          if (headers) {
            for (const [key2, value] of Object.entries(headers)) {
              options.headers[key2.toLowerCase()] = value;
            }
          }
        } else if (websocket.listenerCount("redirect") === 0) {
          const isSameHost = isIpcUrl ? websocket._originalIpc ? opts.socketPath === websocket._originalHostOrSocketPath : false : websocket._originalIpc ? false : parsedUrl.host === websocket._originalHostOrSocketPath;
          if (!isSameHost || websocket._originalSecure && !isSecure) {
            delete opts.headers.authorization;
            delete opts.headers.cookie;
            if (!isSameHost) delete opts.headers.host;
            opts.auth = void 0;
          }
        }
        if (opts.auth && !options.headers.authorization) {
          options.headers.authorization = "Basic " + Buffer.from(opts.auth).toString("base64");
        }
        try {
          req = websocket._req = request(opts);
        } catch (err) {
          if (websocket._redirects === 0) throw err;
          emitErrorAndClose(websocket, err);
          return;
        }
        if (websocket._redirects) {
          websocket.emit("redirect", websocket.url, req);
        }
      } else {
        req = websocket._req = request(opts);
      }
      if (opts.timeout) {
        req.on("timeout", () => {
          abortHandshake(websocket, req, "Opening handshake has timed out");
        });
      }
      req.on("error", (err) => {
        if (req === null || req[kAborted]) return;
        req = websocket._req = null;
        emitErrorAndClose(websocket, err);
      });
      req.on("information", (info2) => {
        if (req[kAborted]) return;
        abortHandshake(
          websocket,
          req,
          `Unexpected server response: ${info2.statusCode}`
        );
      });
      req.on("response", (res) => {
        if (req[kAborted]) return;
        const location = res.headers.location;
        const statusCode = res.statusCode;
        if (location && opts.followRedirects && statusCode >= 300 && statusCode < 400) {
          if (++websocket._redirects > opts.maxRedirects) {
            abortHandshake(websocket, req, "Maximum redirects exceeded");
            return;
          }
          req.abort();
          let addr;
          try {
            addr = new URL2(location, address);
          } catch (e) {
            const err = new SyntaxError(`Invalid URL: ${location}`);
            emitErrorAndClose(websocket, err);
            return;
          }
          initAsClient(websocket, addr, protocols, options);
        } else if (!websocket.emit("unexpected-response", req, res)) {
          abortHandshake(
            websocket,
            req,
            `Unexpected server response: ${res.statusCode}`
          );
        }
      });
      req.on("upgrade", (res, socket, head) => {
        if (req[kAborted]) return;
        websocket.emit("upgrade", res);
        if (websocket.readyState !== WebSocket2.CONNECTING) return;
        req = websocket._req = null;
        const upgrade = res.headers.upgrade;
        if (upgrade === void 0 || upgrade.toLowerCase() !== "websocket") {
          abortHandshake(websocket, socket, "Invalid Upgrade header");
          return;
        }
        const digest = createHash("sha1").update(key + GUID).digest("base64");
        if (res.headers["sec-websocket-accept"] !== digest) {
          abortHandshake(websocket, socket, "Invalid Sec-WebSocket-Accept header");
          return;
        }
        const serverProt = res.headers["sec-websocket-protocol"];
        let protError;
        if (serverProt !== void 0) {
          if (!protocolSet.size) {
            protError = "Server sent a subprotocol but none was requested";
          } else if (!protocolSet.has(serverProt)) {
            protError = "Server sent an invalid subprotocol";
          }
        } else if (protocolSet.size) {
          protError = "Server sent no subprotocol";
        }
        if (protError) {
          abortHandshake(websocket, socket, protError);
          return;
        }
        if (serverProt) websocket._protocol = serverProt;
        const secWebSocketExtensions = res.headers["sec-websocket-extensions"];
        if (secWebSocketExtensions !== void 0) {
          if (!perMessageDeflate) {
            const message = "Server sent a Sec-WebSocket-Extensions header but no extension was requested";
            abortHandshake(websocket, socket, message);
            return;
          }
          let extensions;
          try {
            extensions = parse(secWebSocketExtensions);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Extensions header";
            abortHandshake(websocket, socket, message);
            return;
          }
          const extensionNames = Object.keys(extensions);
          if (extensionNames.length !== 1 || extensionNames[0] !== PerMessageDeflate2.extensionName) {
            const message = "Server indicated an extension that was not requested";
            abortHandshake(websocket, socket, message);
            return;
          }
          try {
            perMessageDeflate.accept(extensions[PerMessageDeflate2.extensionName]);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Extensions header";
            abortHandshake(websocket, socket, message);
            return;
          }
          websocket._extensions[PerMessageDeflate2.extensionName] = perMessageDeflate;
        }
        websocket.setSocket(socket, head, {
          allowSynchronousEvents: opts.allowSynchronousEvents,
          generateMask: opts.generateMask,
          maxBufferedChunks: opts.maxBufferedChunks,
          maxFragments: opts.maxFragments,
          maxPayload: opts.maxPayload,
          skipUTF8Validation: opts.skipUTF8Validation
        });
      });
      if (opts.finishRequest) {
        opts.finishRequest(req, websocket);
      } else {
        req.end();
      }
      return opts;
    }
    function emitErrorAndClose(websocket, err) {
      websocket._readyState = WebSocket2.CLOSING;
      websocket._errorEmitted = true;
      websocket.emit("error", err);
      websocket.emitClose();
    }
    function netConnect(options) {
      options.path = options.socketPath;
      return net.connect(options);
    }
    function tlsConnect(options) {
      options.path = void 0;
      if (!options.servername && options.servername !== "") {
        options.servername = net.isIP(options.host) ? "" : options.host;
      }
      return tls.connect(options);
    }
    function abortHandshake(websocket, stream, message) {
      websocket._readyState = WebSocket2.CLOSING;
      const err = new Error(message);
      Error.captureStackTrace(err, abortHandshake);
      if (stream.setHeader) {
        stream[kAborted] = true;
        stream.abort();
        if (stream.socket && !stream.socket.destroyed) {
          stream.socket.destroy();
        }
        process.nextTick(emitErrorAndClose, websocket, err);
      } else {
        stream.destroy(err);
        stream.once("error", websocket.emit.bind(websocket, "error"));
        stream.once("close", websocket.emitClose.bind(websocket));
      }
    }
    function sendAfterClose(websocket, data, cb) {
      if (data) {
        const length = isBlob(data) ? data.size : toBuffer(data).length;
        if (websocket._socket) websocket._sender._bufferedBytes += length;
        else websocket._bufferedAmount += length;
      }
      if (cb) {
        const err = new Error(
          `WebSocket is not open: readyState ${websocket.readyState} (${readyStates[websocket.readyState]})`
        );
        process.nextTick(cb, err);
      }
    }
    function receiverOnConclude(code, reason) {
      const websocket = this[kWebSocket];
      websocket._closeFrameReceived = true;
      websocket._closeCode = code;
      if (reason.length === 0) {
        websocket._closeMessage = EMPTY_BUFFER;
      } else {
        websocket._closeMessage = Buffer.allocUnsafeSlow(reason.length);
        websocket._closeMessage.set(reason);
      }
      if (websocket._socket[kWebSocket] === void 0) return;
      websocket._socket.removeListener("data", socketOnData);
      process.nextTick(resume, websocket._socket);
      if (code === 1005) websocket.close();
      else websocket.close(code, reason);
    }
    function receiverOnDrain() {
      const websocket = this[kWebSocket];
      if (!websocket.isPaused) websocket._socket.resume();
    }
    function receiverOnError(err) {
      const websocket = this[kWebSocket];
      if (websocket._socket[kWebSocket] !== void 0) {
        websocket._socket.removeListener("data", socketOnData);
        process.nextTick(resume, websocket._socket);
        websocket.close(err[kStatusCode]);
      }
      if (!websocket._errorEmitted) {
        websocket._errorEmitted = true;
        websocket.emit("error", err);
      }
    }
    function receiverOnFinish() {
      this[kWebSocket].emitClose();
    }
    function receiverOnMessage(data, isBinary) {
      this[kWebSocket].emit("message", data, isBinary);
    }
    function receiverOnPing(data) {
      const websocket = this[kWebSocket];
      if (websocket._autoPong && websocket.readyState === WebSocket2.OPEN) {
        if (websocket._maxPendingAutoPongs > 0 && websocket._pendingAutoPongs >= websocket._maxPendingAutoPongs) {
          websocket.terminate();
        } else {
          websocket._pendingAutoPongs++;
          websocket.pong(data, !this._isServer, websocket._autoPongComplete);
        }
      }
      websocket.emit("ping", data);
    }
    function autoPongComplete(websocket) {
      websocket._pendingAutoPongs--;
    }
    function receiverOnPong(data) {
      this[kWebSocket].emit("pong", data);
    }
    function resume(stream) {
      stream.resume();
    }
    function senderOnError(err) {
      const websocket = this[kWebSocket];
      if (websocket.readyState === WebSocket2.CLOSED) return;
      if (websocket.readyState === WebSocket2.OPEN) {
        websocket._readyState = WebSocket2.CLOSING;
        setCloseTimer(websocket);
      }
      this._socket.end();
      if (!websocket._errorEmitted) {
        websocket._errorEmitted = true;
        websocket.emit("error", err);
      }
    }
    function setCloseTimer(websocket) {
      websocket._closeTimer = setTimeout(
        websocket._socket.destroy.bind(websocket._socket),
        websocket._closeTimeout
      );
    }
    function socketOnClose() {
      const websocket = this[kWebSocket];
      this.removeListener("close", socketOnClose);
      this.removeListener("data", socketOnData);
      this.removeListener("end", socketOnEnd);
      websocket._readyState = WebSocket2.CLOSING;
      if (!this._readableState.endEmitted && !websocket._closeFrameReceived && !websocket._receiver._writableState.errorEmitted && this._readableState.length !== 0) {
        const chunk = this.read(this._readableState.length);
        websocket._receiver.write(chunk);
      }
      websocket._receiver.end();
      this[kWebSocket] = void 0;
      clearTimeout(websocket._closeTimer);
      if (websocket._receiver._writableState.finished || websocket._receiver._writableState.errorEmitted) {
        websocket.emitClose();
      } else {
        websocket._receiver.on("error", receiverOnFinish);
        websocket._receiver.on("finish", receiverOnFinish);
      }
    }
    function socketOnData(chunk) {
      if (!this[kWebSocket]._receiver.write(chunk)) {
        this.pause();
      }
    }
    function socketOnEnd() {
      const websocket = this[kWebSocket];
      websocket._readyState = WebSocket2.CLOSING;
      websocket._receiver.end();
      this.end();
    }
    function socketOnError() {
      const websocket = this[kWebSocket];
      this.removeListener("error", socketOnError);
      this.on("error", NOOP);
      if (websocket) {
        websocket._readyState = WebSocket2.CLOSING;
        this.destroy();
      }
    }
  }
});

// node_modules/ws/lib/stream.js
var require_stream = __commonJS({
  "node_modules/ws/lib/stream.js"(exports, module) {
    "use strict";
    var WebSocket2 = require_websocket();
    var { Duplex } = __require("stream");
    function emitClose(stream) {
      stream.emit("close");
    }
    function duplexOnEnd() {
      if (!this.destroyed && this._writableState.finished) {
        this.destroy();
      }
    }
    function duplexOnError(err) {
      this.removeListener("error", duplexOnError);
      this.destroy();
      if (this.listenerCount("error") === 0) {
        this.emit("error", err);
      }
    }
    function createWebSocketStream2(ws, options) {
      let terminateOnDestroy = true;
      const duplex = new Duplex({
        ...options,
        autoDestroy: false,
        emitClose: false,
        objectMode: false,
        writableObjectMode: false
      });
      ws.on("message", function message(msg, isBinary) {
        const data = !isBinary && duplex._readableState.objectMode ? msg.toString() : msg;
        if (!duplex.push(data)) ws.pause();
      });
      ws.once("error", function error(err) {
        if (duplex.destroyed) return;
        terminateOnDestroy = false;
        duplex.destroy(err);
      });
      ws.once("close", function close() {
        if (duplex.destroyed) return;
        duplex.push(null);
      });
      duplex._destroy = function(err, callback) {
        if (ws.readyState === ws.CLOSED) {
          callback(err);
          process.nextTick(emitClose, duplex);
          return;
        }
        let called = false;
        ws.once("error", function error(err2) {
          called = true;
          callback(err2);
        });
        ws.once("close", function close() {
          if (!called) callback(err);
          process.nextTick(emitClose, duplex);
        });
        if (terminateOnDestroy) ws.terminate();
      };
      duplex._final = function(callback) {
        if (ws.readyState === ws.CONNECTING) {
          ws.once("open", function open() {
            duplex._final(callback);
          });
          return;
        }
        if (ws._socket === null) return;
        if (ws._socket._writableState.finished) {
          callback();
          if (duplex._readableState.endEmitted) duplex.destroy();
        } else {
          ws._socket.once("finish", function finish() {
            callback();
          });
          ws.close();
        }
      };
      duplex._read = function() {
        if (ws.isPaused) ws.resume();
      };
      duplex._write = function(chunk, encoding, callback) {
        if (ws.readyState === ws.CONNECTING) {
          ws.once("open", function open() {
            duplex._write(chunk, encoding, callback);
          });
          return;
        }
        ws.send(chunk, callback);
      };
      duplex.on("end", duplexOnEnd);
      duplex.on("error", duplexOnError);
      return duplex;
    }
    module.exports = createWebSocketStream2;
  }
});

// node_modules/ws/lib/subprotocol.js
var require_subprotocol = __commonJS({
  "node_modules/ws/lib/subprotocol.js"(exports, module) {
    "use strict";
    var { tokenChars } = require_validation();
    function parse(header) {
      const protocols = /* @__PURE__ */ new Set();
      let start = -1;
      let end = -1;
      let i = 0;
      for (i; i < header.length; i++) {
        const code = header.charCodeAt(i);
        if (end === -1 && tokenChars[code] === 1) {
          if (start === -1) start = i;
        } else if (i !== 0 && (code === 32 || code === 9)) {
          if (end === -1 && start !== -1) end = i;
        } else if (code === 44) {
          if (start === -1) {
            throw new SyntaxError(`Unexpected character at index ${i}`);
          }
          if (end === -1) end = i;
          const protocol2 = header.slice(start, end);
          if (protocols.has(protocol2)) {
            throw new SyntaxError(`The "${protocol2}" subprotocol is duplicated`);
          }
          protocols.add(protocol2);
          start = end = -1;
        } else {
          throw new SyntaxError(`Unexpected character at index ${i}`);
        }
      }
      if (start === -1 || end !== -1) {
        throw new SyntaxError("Unexpected end of input");
      }
      const protocol = header.slice(start, i);
      if (protocols.has(protocol)) {
        throw new SyntaxError(`The "${protocol}" subprotocol is duplicated`);
      }
      protocols.add(protocol);
      return protocols;
    }
    module.exports = { parse };
  }
});

// node_modules/ws/lib/websocket-server.js
var require_websocket_server = __commonJS({
  "node_modules/ws/lib/websocket-server.js"(exports, module) {
    "use strict";
    var EventEmitter = __require("events");
    var http2 = __require("http");
    var { Duplex } = __require("stream");
    var { createHash } = __require("crypto");
    var extension2 = require_extension();
    var PerMessageDeflate2 = require_permessage_deflate();
    var subprotocol2 = require_subprotocol();
    var WebSocket2 = require_websocket();
    var { CLOSE_TIMEOUT, GUID, kWebSocket } = require_constants();
    var keyRegex = /^[+/0-9A-Za-z]{22}==$/;
    var RUNNING = 0;
    var CLOSING = 1;
    var CLOSED = 2;
    var WebSocketServer2 = class extends EventEmitter {
      /**
       * Create a `WebSocketServer` instance.
       *
       * @param {Object} options Configuration options
       * @param {Boolean} [options.allowSynchronousEvents=true] Specifies whether
       *     any of the `'message'`, `'ping'`, and `'pong'` events can be emitted
       *     multiple times in the same tick
       * @param {Boolean} [options.autoPong=true] Specifies whether or not to
       *     automatically send a pong in response to a ping
       * @param {Number} [options.backlog=511] The maximum length of the queue of
       *     pending connections
       * @param {Boolean} [options.clientTracking=true] Specifies whether or not to
       *     track clients
       * @param {Number} [options.closeTimeout=30000] Duration in milliseconds to
       *     wait for the closing handshake to finish after `websocket.close()` is
       *     called
       * @param {Function} [options.handleProtocols] A hook to handle protocols
       * @param {String} [options.host] The hostname where to bind the server
       * @param {Number} [options.maxBufferedChunks=262144] The maximum number of
       *     buffered data chunks
       * @param {Number} [options.maxFragments=16384] The maximum number of message
       *     fragments
       * @param {Number} [options.maxPayload=104857600] The maximum allowed message
       *     size
       * @param {Number} [options.maxPendingAutoPongs=60] The maximum number of
       *     pending automatic pongs
       * @param {Boolean} [options.noServer=false] Enable no server mode
       * @param {String} [options.path] Accept only connections matching this path
       * @param {(Boolean|Object)} [options.perMessageDeflate=false] Enable/disable
       *     permessage-deflate
       * @param {Number} [options.port] The port where to bind the server
       * @param {(http.Server|https.Server)} [options.server] A pre-created HTTP/S
       *     server to use
       * @param {Boolean} [options.skipUTF8Validation=false] Specifies whether or
       *     not to skip UTF-8 validation for text and close messages
       * @param {Function} [options.verifyClient] A hook to reject connections
       * @param {Function} [options.WebSocket=WebSocket] Specifies the `WebSocket`
       *     class to use. It must be the `WebSocket` class or class that extends it
       * @param {Function} [callback] A listener for the `listening` event
       */
      constructor(options, callback) {
        super();
        options = {
          allowSynchronousEvents: true,
          autoPong: true,
          maxBufferedChunks: 256 * 1024,
          maxFragments: 16 * 1024,
          maxPayload: 100 * 1024 * 1024,
          maxPendingAutoPongs: 60,
          skipUTF8Validation: false,
          perMessageDeflate: false,
          handleProtocols: null,
          clientTracking: true,
          closeTimeout: CLOSE_TIMEOUT,
          verifyClient: null,
          noServer: false,
          backlog: null,
          // use default (511 as implemented in net.js)
          server: null,
          host: null,
          path: null,
          port: null,
          WebSocket: WebSocket2,
          ...options
        };
        if (options.port == null && !options.server && !options.noServer || options.port != null && (options.server || options.noServer) || options.server && options.noServer) {
          throw new TypeError(
            'One and only one of the "port", "server", or "noServer" options must be specified'
          );
        }
        if (options.port != null) {
          this._server = http2.createServer((req, res) => {
            const body = http2.STATUS_CODES[426];
            res.writeHead(426, {
              Connection: "Upgrade",
              "Content-Length": body.length,
              "Content-Type": "text/plain",
              Upgrade: "websocket"
            });
            res.end(body);
          });
          this._server.listen(
            options.port,
            options.host,
            options.backlog,
            callback
          );
        } else if (options.server) {
          this._server = options.server;
        }
        if (this._server) {
          const emitConnection = this.emit.bind(this, "connection");
          this._removeListeners = addListeners(this._server, {
            listening: this.emit.bind(this, "listening"),
            error: this.emit.bind(this, "error"),
            upgrade: (req, socket, head) => {
              this.handleUpgrade(req, socket, head, emitConnection);
            }
          });
        }
        if (options.perMessageDeflate === true) options.perMessageDeflate = {};
        if (options.clientTracking) {
          this.clients = /* @__PURE__ */ new Set();
          this._shouldEmitClose = false;
        }
        this.options = options;
        this._state = RUNNING;
      }
      /**
       * Returns the bound address, the address family name, and port of the server
       * as reported by the operating system if listening on an IP socket.
       * If the server is listening on a pipe or UNIX domain socket, the name is
       * returned as a string.
       *
       * @return {(Object|String|null)} The address of the server
       * @public
       */
      address() {
        if (this.options.noServer) {
          throw new Error('The server is operating in "noServer" mode');
        }
        if (!this._server) return null;
        return this._server.address();
      }
      /**
       * Stop the server from accepting new connections and emit the `'close'` event
       * when all existing connections are closed.
       *
       * @param {Function} [cb] A one-time listener for the `'close'` event
       * @public
       */
      close(cb) {
        if (this._state === CLOSED) {
          if (cb) {
            this.once("close", () => {
              cb(new Error("The server is not running"));
            });
          }
          process.nextTick(emitClose, this);
          return;
        }
        if (cb) this.once("close", cb);
        if (this._state === CLOSING) return;
        this._state = CLOSING;
        if (this.options.noServer || this.options.server) {
          if (this._server) {
            this._removeListeners();
            this._removeListeners = this._server = null;
          }
          if (this.clients) {
            if (!this.clients.size) {
              process.nextTick(emitClose, this);
            } else {
              this._shouldEmitClose = true;
            }
          } else {
            process.nextTick(emitClose, this);
          }
        } else {
          const server = this._server;
          this._removeListeners();
          this._removeListeners = this._server = null;
          server.close(() => {
            emitClose(this);
          });
        }
      }
      /**
       * See if a given request should be handled by this server instance.
       *
       * @param {http.IncomingMessage} req Request object to inspect
       * @return {Boolean} `true` if the request is valid, else `false`
       * @public
       */
      shouldHandle(req) {
        if (this.options.path) {
          const index = req.url.indexOf("?");
          const pathname = index !== -1 ? req.url.slice(0, index) : req.url;
          if (pathname !== this.options.path) return false;
        }
        return true;
      }
      /**
       * Handle a HTTP Upgrade request.
       *
       * @param {http.IncomingMessage} req The request object
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Function} cb Callback
       * @public
       */
      handleUpgrade(req, socket, head, cb) {
        socket.on("error", socketOnError);
        const key = req.headers["sec-websocket-key"];
        const upgrade = req.headers.upgrade;
        const version = req.headers["sec-websocket-version"];
        if (req.method !== "GET") {
          const message = "Invalid HTTP method";
          abortHandshakeOrEmitwsClientError(this, req, socket, 405, message, {
            Allow: "GET"
          });
          return;
        }
        if (upgrade === void 0 || upgrade.toLowerCase() !== "websocket") {
          const message = "Invalid Upgrade header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
          return;
        }
        if (key === void 0 || !keyRegex.test(key)) {
          const message = "Missing or invalid Sec-WebSocket-Key header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
          return;
        }
        if (version !== "13" && version !== "8") {
          const message = "Missing or invalid Sec-WebSocket-Version header";
          abortHandshakeOrEmitwsClientError(this, req, socket, 400, message, {
            "Sec-WebSocket-Version": "13, 8"
          });
          return;
        }
        if (!this.shouldHandle(req)) {
          abortHandshake(socket, 400);
          return;
        }
        const secWebSocketProtocol = req.headers["sec-websocket-protocol"];
        let protocols = /* @__PURE__ */ new Set();
        if (secWebSocketProtocol !== void 0) {
          try {
            protocols = subprotocol2.parse(secWebSocketProtocol);
          } catch (err) {
            const message = "Invalid Sec-WebSocket-Protocol header";
            abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
            return;
          }
        }
        const secWebSocketExtensions = req.headers["sec-websocket-extensions"];
        const extensions = {};
        if (this.options.perMessageDeflate && secWebSocketExtensions !== void 0) {
          const perMessageDeflate = new PerMessageDeflate2({
            ...this.options.perMessageDeflate,
            isServer: true,
            maxPayload: this.options.maxPayload
          });
          try {
            const offers = extension2.parse(secWebSocketExtensions);
            if (offers[PerMessageDeflate2.extensionName]) {
              perMessageDeflate.accept(offers[PerMessageDeflate2.extensionName]);
              extensions[PerMessageDeflate2.extensionName] = perMessageDeflate;
            }
          } catch (err) {
            const message = "Invalid or unacceptable Sec-WebSocket-Extensions header";
            abortHandshakeOrEmitwsClientError(this, req, socket, 400, message);
            return;
          }
        }
        if (this.options.verifyClient) {
          const info2 = {
            origin: req.headers[`${version === "8" ? "sec-websocket-origin" : "origin"}`],
            secure: !!(req.socket.authorized || req.socket.encrypted),
            req
          };
          if (this.options.verifyClient.length === 2) {
            this.options.verifyClient(info2, (verified, code, message, headers) => {
              if (!verified) {
                return abortHandshake(socket, code || 401, message, headers);
              }
              this.completeUpgrade(
                extensions,
                key,
                protocols,
                req,
                socket,
                head,
                cb
              );
            });
            return;
          }
          if (!this.options.verifyClient(info2)) return abortHandshake(socket, 401);
        }
        this.completeUpgrade(extensions, key, protocols, req, socket, head, cb);
      }
      /**
       * Upgrade the connection to WebSocket.
       *
       * @param {Object} extensions The accepted extensions
       * @param {String} key The value of the `Sec-WebSocket-Key` header
       * @param {Set} protocols The subprotocols
       * @param {http.IncomingMessage} req The request object
       * @param {Duplex} socket The network socket between the server and client
       * @param {Buffer} head The first packet of the upgraded stream
       * @param {Function} cb Callback
       * @throws {Error} If called more than once with the same socket
       * @private
       */
      completeUpgrade(extensions, key, protocols, req, socket, head, cb) {
        if (!socket.readable || !socket.writable) return socket.destroy();
        if (socket[kWebSocket]) {
          throw new Error(
            "server.handleUpgrade() was called more than once with the same socket, possibly due to a misconfiguration"
          );
        }
        if (this._state > RUNNING) return abortHandshake(socket, 503);
        const digest = createHash("sha1").update(key + GUID).digest("base64");
        const headers = [
          "HTTP/1.1 101 Switching Protocols",
          "Upgrade: websocket",
          "Connection: Upgrade",
          `Sec-WebSocket-Accept: ${digest}`
        ];
        const ws = new this.options.WebSocket(null, void 0, this.options);
        if (protocols.size) {
          const protocol = this.options.handleProtocols ? this.options.handleProtocols(protocols, req) : protocols.values().next().value;
          if (protocol) {
            headers.push(`Sec-WebSocket-Protocol: ${protocol}`);
            ws._protocol = protocol;
          }
        }
        if (extensions[PerMessageDeflate2.extensionName]) {
          const params = extensions[PerMessageDeflate2.extensionName].params;
          const value = extension2.format({
            [PerMessageDeflate2.extensionName]: [params]
          });
          headers.push(`Sec-WebSocket-Extensions: ${value}`);
          ws._extensions = extensions;
        }
        this.emit("headers", headers, req);
        socket.write(headers.concat("\r\n").join("\r\n"));
        socket.removeListener("error", socketOnError);
        ws.setSocket(socket, head, {
          allowSynchronousEvents: this.options.allowSynchronousEvents,
          maxBufferedChunks: this.options.maxBufferedChunks,
          maxFragments: this.options.maxFragments,
          maxPayload: this.options.maxPayload,
          skipUTF8Validation: this.options.skipUTF8Validation
        });
        if (this.clients) {
          this.clients.add(ws);
          ws.on("close", () => {
            this.clients.delete(ws);
            if (this._shouldEmitClose && !this.clients.size) {
              process.nextTick(emitClose, this);
            }
          });
        }
        cb(ws, req);
      }
    };
    module.exports = WebSocketServer2;
    function addListeners(server, map) {
      for (const event of Object.keys(map)) server.on(event, map[event]);
      return function removeListeners() {
        for (const event of Object.keys(map)) {
          server.removeListener(event, map[event]);
        }
      };
    }
    function emitClose(server) {
      server._state = CLOSED;
      server.emit("close");
    }
    function socketOnError() {
      this.destroy();
    }
    function abortHandshake(socket, code, message, headers) {
      message = message || http2.STATUS_CODES[code];
      headers = {
        Connection: "close",
        "Content-Type": "text/html",
        "Content-Length": Buffer.byteLength(message),
        ...headers
      };
      socket.once("finish", socket.destroy);
      socket.end(
        `HTTP/1.1 ${code} ${http2.STATUS_CODES[code]}\r
` + Object.keys(headers).map((h) => `${h}: ${headers[h]}`).join("\r\n") + "\r\n\r\n" + message
      );
    }
    function abortHandshakeOrEmitwsClientError(server, req, socket, code, message, headers) {
      if (server.listenerCount("wsClientError")) {
        const err = new Error(message);
        Error.captureStackTrace(err, abortHandshakeOrEmitwsClientError);
        server.emit("wsClientError", err, socket, req);
      } else {
        abortHandshake(socket, code, message, headers);
      }
    }
  }
});

// srv/main.mjs
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { randomBytes } from "node:crypto";

// node_modules/ws/wrapper.mjs
var import_stream = __toESM(require_stream(), 1);
var import_extension = __toESM(require_extension(), 1);
var import_permessage_deflate = __toESM(require_permessage_deflate(), 1);
var import_receiver = __toESM(require_receiver(), 1);
var import_sender = __toESM(require_sender(), 1);
var import_subprotocol = __toESM(require_subprotocol(), 1);
var import_websocket = __toESM(require_websocket(), 1);
var import_websocket_server = __toESM(require_websocket_server(), 1);

// ../game/js/types.js
var TYPES = [
  { "id": "apple", "name": "Apple", "mat": "soft", "col": "b", "d": [0.243, 0.26, 0.242], "s": 0.254, "tr": 0, "l0": [330, 0, 1980, 3300, 1542, 4620], "l1": [143, 7704, 8564, 9136, 534, 9708] },
  { "id": "banana", "name": "Banana", "mat": "soft", "col": "b", "d": [0.164, 0.25, 0.207], "s": 0.227, "tr": 0, "l0": [710, 10776, 15036, 17876, 1908, 20716], "l1": [279, 24532, 26208, 27324, 810, 28440] },
  { "id": "orange", "name": "Orange", "mat": "soft", "col": "b", "d": [0.206, 0.22, 0.207], "s": 0.216, "tr": 0, "l0": [206, 30060, 31296, 32120, 1200, 32944], "l1": [28, 35344, 35512, 35624, 132, 35736] },
  { "id": "tomato", "name": "Tomato", "mat": "soft", "col": "b", "d": [0.186, 0.2, 0.185], "s": 0.195, "tr": 0, "l0": [330, 36e3, 37980, 39300, 1542, 40620], "l1": [125, 43704, 44456, 44956, 534, 45456] },
  { "id": "donut", "name": "Donut", "mat": "soft", "col": "b", "d": [0.257, 0.112, 0.257], "s": 0.226, "tr": 0, "l0": [2214, 46524, 59808, 68664, 10476, 77520], "l1": [192, 98472, 99624, 100392, 480, 101160] },
  { "id": "can", "name": "Soda can", "mat": "metal", "col": "b", "d": [0.108, 0.2, 0.107], "s": 0.166, "tr": 0, "l0": [560, 102120, 105480, 107720, 2442, 109960], "l1": [302, 114844, 116656, 117864, 714, 119072] },
  { "id": "crushed", "name": "Crushed can", "mat": "metal", "col": "b", "d": [0.12, 0.125, 0.12], "s": 0.123, "tr": 0, "l0": [429, 120500, 123076, 124792, 1035, 126508], "l1": [208, 128580, 129828, 130660, 414, 131492] },
  { "id": "cupcake", "name": "Cupcake", "mat": "soft", "col": "b", "d": [0.189, 0.28, 0.188], "s": 0.248, "tr": 0, "l0": [855, 132320, 137452, 140872, 4029, 144292], "l1": [223, 152352, 153692, 154584, 564, 155476] },
  { "id": "burger", "name": "Burger", "mat": "soft", "col": "b", "d": [0.28, 0.201, 0.285], "s": 0.269, "tr": 0, "l0": [1191, 156604, 163752, 168516, 6561, 173280], "l1": [370, 186404, 188624, 190104, 1122, 191584] },
  { "id": "hotdog", "name": "Hot dog", "mat": "soft", "col": "b", "d": [0.36, 0.11, 0.145], "s": 0.27, "tr": 0, "l0": [813, 193828, 198708, 201960, 2544, 205212], "l1": [124, 210300, 211044, 211540, 396, 212036] },
  { "id": "fries", "name": "Fries", "mat": "soft", "col": "b", "d": [0.145, 0.33, 0.08], "s": 0.243, "tr": 0, "l0": [400, 212828, 215228, 216828, 2028, 218428], "l1": [225, 222484, 223836, 224736, 1050, 225636] },
  { "id": "coffee", "name": "Coffee cup", "mat": "glass", "col": "b", "d": [0.157, 0.2, 0.156], "s": 0.185, "tr": 0, "l0": [372, 227736, 229968, 231456, 1887, 232944], "l1": [255, 236720, 238252, 239272, 654, 240292] },
  { "id": "mushroom", "name": "Mushroom", "mat": "soft", "col": "b", "d": [0.218, 0.22, 0.213], "s": 0.218, "tr": 0, "l0": [407, 241600, 244044, 245672, 1842, 247300], "l1": [187, 250984, 252108, 252856, 486, 253604] },
  { "id": "lolly", "name": "Lollipop", "mat": "plastic", "col": "b", "d": [0.15, 0.42, 0.069], "s": 0.292, "tr": 0, "l0": [1456, 254576, 263312, 269136, 3138, 274960], "l1": [342, 281236, 283288, 284656, 648, 286024] },
  { "id": "toycar", "name": "Toy car", "mat": "plastic", "col": "b", "d": [0.173, 0.159, 0.28], "s": 0.239, "tr": 0, "l0": [957, 287320, 293064, 296892, 1761, 300720], "l1": [392, 304244, 306596, 308164, 477, 309732] },
  { "id": "toytruck", "name": "Toy truck", "mat": "plastic", "col": "b", "d": [0.173, 0.165, 0.264], "s": 0.23, "tr": 0, "l0": [873, 310688, 315928, 319420, 1659, 322912], "l1": [389, 326232, 328568, 330124, 477, 331680] },
  { "id": "egg", "name": "Egg", "mat": "soft", "col": "b", "d": [0.189, 0.25, 0.195], "s": 0.23, "tr": 0, "l0": [399, 332636, 335032, 336628, 2142, 338224], "l1": [120, 342508, 343228, 343708, 576, 344188] },
  { "id": "carrot", "name": "Carrot", "mat": "soft", "col": "b", "d": [0.102, 0.36, 0.107], "s": 0.259, "tr": 0, "l0": [674, 345340, 349384, 352080, 2778, 354776], "l1": [500, 360332, 363332, 365332, 1260, 367332] },
  { "id": "coin", "name": "Gold coin", "mat": "metal", "col": "b", "d": [0.222, 0.222, 0.044], "s": 0.176, "tr": 0, "l0": [360, 369852, 372012, 373452, 1908, 374892], "l1": [228, 378708, 380076, 380988, 540, 381900] },
  { "id": "bottle", "name": "Soda bottle", "mat": "glass", "col": "b", "d": [0.114, 0.33, 0.114], "s": 0.246, "tr": 0, "l0": [371, 382980, 385208, 386692, 1584, 388176], "l1": [242, 391344, 392796, 393764, 558, 394732] },
  { "id": "milk", "name": "Milk carton", "mat": "soft", "col": "b", "d": [0.139, 0.34, 0.143], "s": 0.264, "tr": 0, "l0": [210, 395848, 397108, 397948, 816, 398788], "l1": [141, 400420, 401268, 401832, 342, 402396] },
  { "id": "ketchup", "name": "Ketchup", "mat": "plastic", "col": "b", "d": [0.14, 0.33, 0.11], "s": 0.251, "tr": 0, "l0": [389, 403080, 405416, 406972, 1896, 408528], "l1": [221, 412320, 413648, 414532, 510, 415416] },
  { "id": "pineapple", "name": "Pineapple", "mat": "soft", "col": "b", "d": [0.208, 0.4, 0.209], "s": 0.329, "tr": 0, "l0": [1099, 416436, 423032, 427428, 2508, 431824], "l1": [319, 436840, 438756, 440032, 834, 441308] },
  { "id": "watermelon", "name": "Watermelon", "mat": "soft", "col": "b", "d": [0.4, 0.328, 0.331], "s": 0.376, "tr": 0, "l0": [2412, 442976, 457448, 467096, 5562, 476744], "l1": [538, 487868, 491096, 493248, 1380, 495400] },
  { "id": "pumpkin", "name": "Pumpkin", "mat": "soft", "col": "b", "d": [0.47, 0.295, 0.474], "s": 0.439, "tr": 0, "l0": [434, 498160, 500764, 502500, 1920, 504236], "l1": [178, 508076, 509144, 509856, 774, 510568] },
  { "id": "pizza", "name": "Pizza", "mat": "soft", "col": "b", "d": [0.56, 0.044, 0.56], "s": 0.4, "tr": 0, "l0": [1145, 512116, 518988, 523568, 5676, 528148], "l1": [637, 539500, 543324, 545872, 1440, 548420] },
  { "id": "cake", "name": "Birthday cake", "mat": "soft", "col": "b", "d": [0.73, 0.46, 0.73], "s": 0.678, "tr": 0, "l0": [1716, 551300, 561596, 568460, 8304, 575324], "l1": [630, 591932, 595712, 598232, 2040, 600752] },
  { "id": "pan", "name": "Frying pan", "mat": "metal", "col": "b", "d": [0.33, 0.06, 0.516], "s": 0.367, "tr": 0, "l0": [465, 604832, 607624, 609484, 1020, 611344], "l1": [194, 613384, 614548, 615324, 330, 616100] },
  { "id": "pot", "name": "Cooking pot", "mat": "metal", "col": "b", "d": [0.315, 0.179, 0.414], "s": 0.35, "tr": 0, "l0": [463, 616760, 619540, 621392, 1038, 623244], "l1": [196, 625320, 626496, 627280, 318, 628064] },
  { "id": "books", "name": "Books", "mat": "soft", "col": "b", "d": [0.391, 0.27, 0.246], "s": 0.344, "tr": 0, "l0": [221, 628700, 630028, 630912, 1008, 631796], "l1": [106, 633812, 634448, 634872, 186, 635296] },
  { "id": "succulent", "name": "Little plant", "mat": "leaf", "col": "b", "d": [0.322, 0.3, 0.288], "s": 0.313, "tr": 0, "l0": [778, 635668, 640336, 643448, 4308, 646560], "l1": [267, 655176, 656780, 657848, 642, 658916] },
  { "id": "pillow", "name": "Pillow", "mat": "soft", "col": "b", "d": [0.506, 0.489, 0.195], "s": 0.435, "tr": 0, "l0": [96, 660200, 660776, 661160, 150, 661544], "l1": [96, 661844, 662420, 662804, 150, 663188] },
  { "id": "laptop", "name": "Laptop", "mat": "metal", "col": "b", "d": [0.408, 0.25, 0.371], "s": 0.372, "tr": 0, "l0": [173, 663488, 664528, 665220, 918, 665912], "l1": [76, 667748, 668204, 668508, 204, 668812] },
  { "id": "radio", "name": "Radio", "mat": "plastic", "col": "b", "d": [0.432, 0.313, 0.134], "s": 0.347, "tr": 0, "l0": [340, 669220, 671260, 672620, 1020, 673980], "l1": [162, 676020, 676992, 677640, 330, 678288] },
  { "id": "gift", "name": "Gift", "mat": "soft", "col": "b", "d": [0.455, 0.294, 0.315], "s": 0.402, "tr": 0, "l0": [486, 678948, 681864, 683808, 1008, 685752], "l1": [217, 687768, 689072, 689940, 321, 690808] },
  { "id": "giftg", "name": "Round gift", "mat": "soft", "col": "b", "d": [0.428, 0.364, 0.428], "s": 0.417, "tr": 0, "l0": [489, 691452, 694388, 696344, 1014, 698300], "l1": [240, 700328, 701768, 702728, 324, 703688] },
  { "id": "bucket", "name": "Bucket", "mat": "metal", "col": "b", "d": [0.293, 0.39, 0.293], "s": 0.356, "tr": 0, "l0": [280, 704336, 706016, 707136, 912, 708256], "l1": [66, 710080, 710476, 710740, 102, 711004] },
  { "id": "pylon", "name": "Pylon", "mat": "plastic", "col": "b", "d": [0.455, 0.5, 0.455], "s": 0.485, "tr": 0, "l0": [173, 711208, 712248, 712940, 1020, 713632], "l1": [120, 715672, 716392, 716872, 324, 717352] },
  { "id": "lamp", "name": "Table lamp", "mat": "glass", "col": "b", "d": [0.304, 0.629, 0.351], "s": 0.518, "tr": 0, "l0": [273, 718e3, 719640, 720732, 1548, 721824], "l1": [120, 724920, 725640, 726120, 228, 726600] },
  { "id": "cat", "name": "Cat", "mat": "animal", "col": "b", "d": [0.145, 0.456, 0.576], "s": 0.456, "tr": 0, "limbs": [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [1e-3, 6e-3, -0.041], [0, 0, 0]], "l0": [379, 727056, 729332, 730848, 1020, 732364], "l1": [170, 734404, 735424, 736104, 330, 736784] },
  { "id": "pug", "name": "Pug", "mat": "animal", "col": "b", "d": [0.224, 0.423, 0.541], "s": 0.456, "tr": 0, "l0": [421, 737444, 739972, 741656, 1020, 743340], "l1": [180, 745380, 746460, 747180, 330, 747900] },
  { "id": "flowerp", "name": "Purple tulip", "mat": "leaf", "col": "b", "d": [0.209, 0.5, 0.192], "s": 0.386, "tr": 0, "l0": [370, 748560, 750780, 752260, 1638, 753740], "l1": [95, 757016, 757588, 757968, 246, 758348] },
  { "id": "flowerr", "name": "Red tulip", "mat": "leaf", "col": "b", "d": [0.209, 0.5, 0.192], "s": 0.386, "tr": 0, "l0": [370, 758840, 761060, 762540, 1638, 764020], "l1": [95, 767296, 767868, 768248, 246, 768628] },
  { "id": "flowery", "name": "Yellow tulip", "mat": "leaf", "col": "b", "d": [0.209, 0.5, 0.192], "s": 0.386, "tr": 0, "l0": [370, 769120, 771340, 772820, 1638, 774300], "l1": [95, 777576, 778148, 778528, 246, 778908] },
  { "id": "skull", "name": "Old skull", "mat": "stone", "col": "b", "d": [0.229, 0.306, 0.234], "s": 0.28, "tr": 0, "l0": [301, 779400, 781208, 782412, 1014, 783616], "l1": [140, 785644, 786484, 787044, 324, 787604] },
  { "id": "trophy", "name": "Trophy", "mat": "metal", "col": "b", "d": [0.509, 0.418, 0.413], "s": 0.477, "tr": 0, "l0": [455, 788252, 790984, 792804, 1032, 794624], "l1": [219, 796688, 798004, 798880, 324, 799756] },
  { "id": "backpack", "name": "Backpack", "mat": "soft", "col": "b", "d": [0.601, 0.605, 0.295], "s": 0.54, "tr": 0, "l0": [1423, 800404, 808944, 814636, 4098, 820328], "l1": [825, 828524, 833476, 836776, 1287, 840076] },
  { "id": "cone", "name": "Traffic cone", "mat": "plastic", "col": "b", "d": [0.559, 0.72, 0.559], "s": 0.664, "tr": 0, "l0": [297, 842652, 844436, 845624, 1305, 846812], "l1": [211, 849424, 850692, 851536, 510, 852380] },
  { "id": "box", "name": "Cardboard box", "mat": "soft", "col": "b", "d": [0.848, 0.66, 0.661], "s": 0.783, "tr": 0, "l0": [120, 853400, 854120, 854600, 660, 855080], "l1": [120, 856400, 857120, 857600, 564, 858080] },
  { "id": "chair", "name": "Chair", "mat": "wood", "col": "u", "d": [0.481, 1.02, 0.527], "s": 0.829, "tr": 0, "l0": [516, 859208, 862304, 864368, 1920, 866432], "l1": [324, 870272, 872216, 873512, 1200, 874808] },
  { "id": "stool", "name": "Bar stool", "mat": "wood", "col": "u", "d": [0.387, 0.8, 0.387], "s": 0.647, "tr": 0, "l0": [637, 877208, 881032, 883580, 3336, 886128], "l1": [349, 892800, 894896, 896292, 1104, 897688] },
  { "id": "trash", "name": "Trash can", "mat": "metal", "col": "b", "d": [0.673, 0.95, 0.673], "s": 0.853, "tr": 0, "l0": [508, 899896, 902944, 904976, 2235, 907008], "l1": [271, 911480, 913108, 914192, 774, 915276] },
  { "id": "skateboard", "name": "Skateboard", "mat": "wood", "col": "b", "d": [0.403, 0.221, 0.873], "s": 0.65, "tr": 0, "l0": [565, 916824, 920216, 922476, 1536, 924736], "l1": [236, 927808, 929224, 930168, 444, 931112] },
  { "id": "suitcase", "name": "Suitcase", "mat": "plastic", "col": "b", "d": [0.413, 0.731, 0.507], "s": 0.633, "tr": 0, "l0": [677, 932e3, 936064, 938772, 1554, 941480], "l1": [280, 944588, 946268, 947388, 384, 948508] },
  { "id": "hydrant", "name": "Fire hydrant", "mat": "metal", "col": "b", "d": [0.581, 0.86, 0.48], "s": 0.741, "tr": 0, "l0": [1746, 949276, 959752, 966736, 7221, 973720], "l1": [937, 988164, 993788, 997536, 1980, 1001284] },
  { "id": "tv", "name": "Old TV", "mat": "plastic", "col": "b", "d": [0.82, 0.54, 0.54], "s": 0.72, "tr": 0, "l0": [348, 1005244, 1007332, 1008724, 1560, 1010116], "l1": [188, 1013236, 1014364, 1015116, 450, 1015868] },
  { "id": "toilet", "name": "Toilet", "mat": "glass", "col": "b", "d": [0.541, 0.78, 0.827], "s": 0.766, "tr": 0, "l0": [448, 1016768, 1019456, 1021248, 1548, 1023040], "l1": [204, 1026136, 1027360, 1028176, 450, 1028992] },
  { "id": "wheelie", "name": "Wheelie bin", "mat": "plastic", "col": "b", "d": [0.536, 0.96, 0.697], "s": 0.835, "tr": 0, "l0": [554, 1029892, 1033216, 1035432, 1800, 1037648], "l1": [208, 1041248, 1042496, 1043328, 495, 1044160] },
  { "id": "chest", "name": "Treasure chest", "mat": "wood", "col": "b", "d": [0.88, 0.793, 0.884], "s": 0.868, "tr": 0, "l0": [866, 1045152, 1050348, 1053812, 1545, 1057276], "l1": [372, 1060368, 1062600, 1064088, 444, 1065576] },
  { "id": "crate", "name": "Wooden crate", "mat": "wood", "col": "b", "d": [0.85, 0.8, 0.891], "s": 0.868, "tr": 0, "l0": [744, 1066464, 1070928, 1073904, 3948, 1076880], "l1": [672, 1084776, 1088808, 1091496, 3492, 1094184] },
  { "id": "bag", "name": "Trash bag", "mat": "soft", "col": "b", "d": [0.628, 0.259, 0.66], "s": 0.568, "tr": 0, "l0": [122, 1101168, 1101900, 1102388, 420, 1102876], "l1": [33, 1103716, 1103916, 1104048, 54, 1104180] },
  { "id": "speaker", "name": "Speaker", "mat": "plastic", "col": "b", "d": [0.278, 0.56, 0.25], "s": 0.45, "tr": 0, "l0": [312, 1104288, 1106160, 1107408, 1020, 1108656], "l1": [130, 1110696, 1111476, 1111996, 330, 1112516] },
  { "id": "tire", "name": "Tyre", "mat": "plastic", "col": "b", "d": [0.28, 0.74, 0.741], "s": 0.638, "tr": 0, "l0": [894, 1113176, 1118540, 1122116, 2892, 1125692], "l1": [240, 1131476, 1132916, 1133876, 612, 1134836] },
  { "id": "plant", "name": "Potted plant", "mat": "leaf", "col": "b", "d": [0.96, 1.25, 0.988], "s": 1.154, "tr": 0, "l0": [844, 1136060, 1141124, 1144500, 2916, 1147876], "l1": [309, 1153708, 1155564, 1156800, 750, 1158036] },
  { "id": "barrel", "name": "Barrel", "mat": "wood", "col": "b", "d": [0.95, 0.98, 0.947], "s": 0.969, "tr": 0, "l0": [1215, 1159536, 1166828, 1171688, 4290, 1176548], "l1": [470, 1185128, 1187948, 1189828, 1656, 1191708] },
  { "id": "cart", "name": "Shopping cart", "mat": "metal", "col": "b", "d": [0.723, 0.801, 1.158], "s": 1.016, "tr": 0, "l0": [1340, 1195020, 1203060, 1208420, 2103, 1213780], "l1": [419, 1217988, 1220504, 1222180, 624, 1223856] },
  { "id": "gumball", "name": "Gumball machine", "mat": "glass", "col": "b", "d": [0.637, 1.35, 0.64], "s": 1.085, "tr": 0, "l0": [2480, 1225104, 1239984, 1249904, 13695, 1259824], "l1": [555, 1287216, 1290548, 1292768, 1716, 1294988] },
  { "id": "hay", "name": "Hay bale", "mat": "soft", "col": "b", "d": [1.222, 1.106, 1.106], "s": 1.183, "tr": 0, "l0": [1590, 1298420, 1307960, 1314320, 5952, 1320680], "l1": [504, 1332584, 1335608, 1337624, 1344, 1339640] },
  { "id": "washer", "name": "Washing machine", "mat": "metal", "col": "b", "d": [0.714, 0.86, 0.722], "s": 0.811, "tr": 0, "l0": [455, 1342328, 1345060, 1346880, 1491, 1348700], "l1": [184, 1351684, 1352788, 1353524, 453, 1354260] },
  { "id": "scooter", "name": "Scooter", "mat": "metal", "col": "b", "d": [0.628, 0.85, 1.343], "s": 1.119, "tr": 0, "l0": [1036, 1355168, 1361384, 1365528, 2955, 1369672], "l1": [391, 1375584, 1377932, 1379496, 708, 1381060] },
  { "id": "dog", "name": "Dog", "mat": "animal", "col": "b", "d": [0.365, 0.679, 1.095], "s": 0.871, "tr": 0, "limbs": [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [-1e-3, 0.012, -0.013], [0, 0, 0]], "l0": [492, 1382476, 1385428, 1387396, 1560, 1389364], "l1": [230, 1392484, 1393864, 1394784, 450, 1395704] },
  { "id": "sheep", "name": "Sheep", "mat": "animal", "col": "b", "d": [0.495, 0.969, 1.32], "s": 1.09, "tr": 0, "l0": [790, 1396604, 1401344, 1404504, 2994, 1407664], "l1": [312, 1413652, 1415524, 1416772, 720, 1418020] },
  { "id": "pig", "name": "Pig", "mat": "animal", "col": "b", "d": [0.467, 0.655, 1.393], "s": 1.073, "tr": 0, "l0": [674, 1419460, 1423504, 1426200, 2994, 1428896], "l1": [282, 1434884, 1436576, 1437704, 714, 1438832] },
  { "id": "armchair", "name": "Armchair", "mat": "soft", "col": "b", "d": [1.176, 1.104, 0.984], "s": 1.131, "tr": 0, "limbs": [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]], "l0": [335, 1440260, 1442272, 1443612, 1560, 1444952], "l1": [196, 1448072, 1449248, 1450032, 384, 1450816] },
  { "id": "sofa", "name": "Sofa", "mat": "soft", "col": "b", "d": [2.156, 1.012, 0.902], "s": 1.705, "tr": 0, "l0": [507, 1451584, 1454628, 1456656, 2688, 1458684], "l1": [196, 1464060, 1465236, 1466020, 384, 1466804] },
  { "id": "couch", "name": "Couch", "mat": "soft", "col": "b", "d": [1.999, 0.813, 1.065], "s": 1.599, "tr": 0, "l0": [1088, 1467572, 1474100, 1478452, 2988, 1482804], "l1": [401, 1488780, 1491188, 1492792, 708, 1494396] },
  { "id": "bench", "name": "Park bench", "mat": "wood", "col": "u", "d": [1.95, 1.104, 0.7], "s": 1.548, "tr": 0, "l0": [1208, 1495812, 1503060, 1507892, 3480, 1512724], "l1": [510, 1519684, 1522744, 1524784, 1788, 1526824] },
  { "id": "fence", "name": "Fence", "mat": "wood", "col": "b", "d": [1.903, 1.115, 0.13], "s": 1.277, "tr": 0, "l0": [1212, 1530400, 1537672, 1542520, 4680, 1547368], "l1": [327, 1556728, 1558692, 156e4, 1722, 1561308] },
  { "id": "bike", "name": "Bicycle", "mat": "metal", "col": "b", "d": [0.448, 0.958, 1.77], "s": 1.341, "tr": 0, "l0": [908, 1564752, 1570200, 1573832, 3078, 1577464], "l1": [434, 1583620, 1586224, 1587960, 768, 1589696] },
  { "id": "arcade", "name": "Arcade machine", "mat": "plastic", "col": "b", "d": [1.063, 1.925, 1.427], "s": 1.677, "tr": 0, "l0": [1316, 1591232, 1599128, 1604392, 2970, 1609656], "l1": [567, 1615596, 1619e3, 1621268, 672, 1623536] },
  { "id": "vending", "name": "Vending machine", "mat": "metal", "col": "b", "d": [1.357, 2.035, 1.289], "s": 1.781, "tr": 0, "l0": [920, 1624880, 1630400, 1634080, 2310, 1637760], "l1": [423, 1642380, 1644920, 1646612, 528, 1648304] },
  { "id": "pinball", "name": "Pinball", "mat": "plastic", "col": "b", "d": [1.253, 1.898, 1.886], "s": 1.773, "tr": 0, "l0": [1670, 1649360, 1659380, 1666060, 3387, 1672740], "l1": [695, 1679516, 1683688, 1686468, 807, 1689248] },
  { "id": "claw", "name": "Claw machine", "mat": "glass", "col": "b", "d": [1.422, 2.13, 1.525], "s": 1.898, "tr": 0, "l0": [1845, 1690864, 1701936, 1709316, 3573, 1716696], "l1": [720, 1723844, 1728164, 1731044, 915, 1733924] },
  { "id": "airhockey", "name": "Air hockey", "mat": "plastic", "col": "b", "d": [2.1, 1.063, 1.47], "s": 1.793, "tr": 0, "l0": [1081, 1735756, 1742244, 1746568, 2646, 1750892], "l1": [501, 1756184, 1759192, 1761196, 705, 1763200] },
  { "id": "fridge", "name": "Fridge", "mat": "metal", "col": "b", "d": [0.86, 1.84, 0.584], "s": 1.407, "tr": 0, "l0": [657, 1764612, 1768556, 1771184, 2991, 1773812], "l1": [326, 1779796, 1781752, 1783056, 654, 1784360] },
  { "id": "bath", "name": "Bathtub", "mat": "glass", "col": "b", "d": [1.75, 0.618, 0.823], "s": 1.356, "tr": 0, "l0": [561, 1785668, 1789036, 1791280, 2994, 1793524], "l1": [272, 1799512, 1801144, 1802232, 720, 1803320] },
  { "id": "umbrella", "name": "Beach umbrella", "mat": "soft", "col": "t", "d": [2.298, 2.55, 2.298], "s": 2.465, "tr": 0.066, "l0": [670, 1804760, 1808780, 1811460, 2712, 1814140], "l1": [327, 1819564, 1821528, 1822836, 1002, 1824144] },
  { "id": "umbrella2", "name": "Parasol", "mat": "soft", "col": "t", "d": [2.298, 2.55, 2.298], "s": 2.465, "tr": 0.066, "l0": [670, 1826148, 1830168, 1832848, 2712, 1835528], "l1": [327, 1840952, 1842916, 1844224, 1002, 1845532] },
  { "id": "table", "name": "Table", "mat": "wood", "col": "u", "d": [1.932, 0.75, 1.027], "s": 1.537, "tr": 0, "l0": [422, 1847536, 1850068, 1851756, 2490, 1853444], "l1": [171, 1858424, 1859452, 1860136, 360, 1860820] },
  { "id": "rtable", "name": "Round table", "mat": "wood", "col": "t", "d": [1.498, 0.84, 1.487], "s": 1.365, "tr": 0.359, "l0": [678, 1861540, 1865608, 1868320, 3456, 1871032], "l1": [341, 1877944, 1879992, 1881356, 873, 1882720] },
  { "id": "snowman", "name": "Snowman", "mat": "soft", "col": "b", "d": [1.461, 2.1, 0.905], "s": 1.753, "tr": 0, "l0": [1635, 1884468, 1894280, 1900820, 7395, 1907360], "l1": [597, 1922152, 1925736, 1928124, 1554, 1930512] },
  { "id": "mannequin", "name": "Mannequin", "mat": "plastic", "col": "b", "d": [1.419, 1.751, 0.86], "s": 1.52, "tr": 0, "l0": [1345, 1933620, 1941692, 1947072, 3003, 1952452], "l1": [536, 1958460, 1961676, 1963820, 717, 1965964] },
  { "id": "rowboat", "name": "Rowing boat", "mat": "wood", "col": "b", "d": [3, 0.925, 2.589], "s": 2.465, "tr": 0, "l0": [1391, 1967400, 1975748, 1981312, 4422, 1986876], "l1": [361, 1995720, 1997888, 1999332, 504, 2000776] },
  { "id": "canoe", "name": "Canoe", "mat": "wood", "col": "b", "d": [1.057, 0.643, 4.05], "s": 2.726, "tr": 0, "l0": [534, 2001784, 2004988, 2007124, 2484, 2009260], "l1": [228, 2014228, 2015596, 2016508, 600, 2017420] },
  { "id": "dumpster", "name": "Dumpster", "mat": "metal", "col": "b", "d": [1.799, 1.37, 2.42], "s": 2.117, "tr": 0, "l0": [1032, 2018620, 2024812, 2028940, 2946, 2033068], "l1": [427, 2038960, 2041524, 2043232, 693, 2044940] },
  { "id": "stopsign", "name": "Stop sign", "mat": "metal", "col": "t", "d": [0.752, 2.6, 0.118], "s": 1.606, "tr": 0.05, "l0": [196, 2046328, 2047504, 2048288, 648, 2049072], "l1": [160, 2050368, 2051328, 2051968, 468, 2052608] },
  { "id": "tent", "name": "Tent", "mat": "soft", "col": "b", "d": [3.434, 2, 3.229], "s": 3.121, "tr": 0, "l0": [634, 2053544, 2057348, 2059884, 2766, 2062420], "l1": [338, 2067952, 2069980, 2071332, 1302, 2072684] },
  { "id": "tentb", "name": "Canvas tent", "mat": "soft", "col": "b", "d": [3.605, 2.1, 3.39], "s": 3.278, "tr": 0, "l0": [634, 2075288, 2079092, 2081628, 2766, 2084164], "l1": [338, 2089696, 2091724, 2093076, 1302, 2094428] },
  { "id": "logs", "name": "Log pile", "mat": "wood", "col": "b", "d": [1.196, 0.976, 2], "s": 1.663, "tr": 0, "l0": [524, 2097032, 2100176, 2102272, 2628, 2104368], "l1": [248, 2109624, 2111112, 2112104, 552, 2113096] },
  { "id": "rock", "name": "Rock", "mat": "stone", "col": "b", "d": [1.625, 0.95, 1.217], "s": 1.429, "tr": 0, "l0": [417, 2114200, 2116704, 2118372, 1548, 2120040], "l1": [66, 2123136, 2123532, 2123796, 300, 2124060] },
  { "id": "stump", "name": "Tree stump", "mat": "wood", "col": "b", "d": [1.497, 0.75, 1.518], "s": 1.356, "tr": 0, "l0": [651, 2124660, 2128568, 2131172, 3318, 2133776], "l1": [296, 2140412, 2142188, 2143372, 756, 2144556] },
  { "id": "bush", "name": "Bush", "mat": "leaf", "col": "b", "d": [1.255, 0.85, 1.152], "s": 1.163, "tr": 0, "l0": [742, 2146068, 2150520, 2153488, 2280, 2156456], "l1": [47, 2161016, 2161300, 2161488, 270, 2161676] },
  { "id": "fruitstand", "name": "Fruit stand", "mat": "wood", "col": "b", "d": [1.407, 1.213, 1.405], "s": 1.373, "tr": 0, "l0": [1577, 2162216, 2171680, 2177988, 3546, 2184296], "l1": [656, 2191388, 2195324, 2197948, 876, 2200572] },
  { "id": "flowerstand", "name": "Flower stand", "mat": "leaf", "col": "b", "d": [1.65, 1.308, 1.652], "s": 1.59, "tr": 0, "l0": [3200, 2202324, 2221524, 2234324, 5400, 2247124], "l1": [1275, 2257924, 2265576, 2270676, 1440, 2275776] },
  { "id": "cow", "name": "Cow", "mat": "animal", "col": "b", "d": [0.636, 1.447, 2.573], "s": 1.953, "tr": 0, "l0": [907, 2278656, 2284100, 2287728, 3e3, 2291356], "l1": [347, 2297356, 2299440, 2300828, 714, 2302216] },
  { "id": "horse", "name": "Horse", "mat": "animal", "col": "b", "d": [0.655, 1.795, 2.405], "s": 1.91, "tr": 0, "l0": [815, 2303644, 2308536, 2311796, 3e3, 2315056], "l1": [307, 2321056, 2322900, 2324128, 714, 2325356] },
  { "id": "stallr", "name": "Red market stall", "mat": "wood", "col": "u", "d": [2.6, 2.9, 2.138], "s": 2.713, "tr": 0, "l0": [2834, 2326784, 2343788, 2355124, 12840, 2366460], "l1": [788, 2392140, 2396868, 2400020, 3840, 2403172] },
  { "id": "stallg", "name": "Green market stall", "mat": "wood", "col": "u", "d": [2.6, 2.9, 2.138], "s": 2.713, "tr": 0, "l0": [2834, 2410852, 2427856, 2439192, 12840, 2450528], "l1": [788, 2476208, 2480936, 2484088, 3840, 2487240] },
  { "id": "wagon", "name": "Market cart", "mat": "wood", "col": "b", "d": [1.995, 1.201, 2.958], "s": 2.44, "tr": 0, "l0": [1483, 2494920, 2503820, 2509752, 2610, 2515684], "l1": [586, 2520904, 2524420, 2526764, 720, 2529108] },
  { "id": "minimill", "name": "Mini windmill", "mat": "wood", "col": "b", "d": [2.23, 2.87, 1.837], "s": 2.572, "tr": 0, "l0": [1175, 2530548, 2537600, 2542300, 2928, 2547e3], "l1": [509, 2552856, 2555912, 2557948, 681, 2559984] },
  { "id": "minicastle", "name": "Mini castle", "mat": "stone", "col": "b", "d": [2.4, 1.562, 2.4], "s": 2.24, "tr": 0, "l0": [1069, 2561348, 2567764, 2572040, 2961, 2576316], "l1": [424, 2582240, 2584784, 2586480, 540, 2588176] },
  { "id": "traffic", "name": "Traffic light", "mat": "metal", "col": "t", "d": [0.496, 4.4, 0.568], "s": 2.737, "tr": 0.124, "l0": [968, 2589256, 2595064, 2598936, 4386, 2602808], "l1": [587, 2611580, 2615104, 2617452, 1176, 2619800] },
  { "id": "lamppost", "name": "Street lamp", "mat": "metal", "col": "t", "d": [0.599, 6, 1.666], "s": 3.908, "tr": 0.3, "l0": [688, 2622152, 2626280, 2629032, 3321, 2631784], "l1": [470, 2638428, 2641248, 2643128, 1080, 2645008] },
  { "id": "fountain", "name": "Fountain", "mat": "stone", "col": "b", "d": [4.712, 2.597, 4.712], "s": 4.288, "tr": 0, "l0": [2218, 2647168, 2660476, 2669348, 11718, 2678220], "l1": [1030, 2701656, 2707836, 2711956, 2820, 2716076] },
  { "id": "garden", "name": "Small tree", "mat": "leaf", "col": "t", "d": [1.548, 3, 1.391], "s": 2.431, "tr": 0.141, "l0": [1166, 2721716, 2728712, 2733376, 3300, 2738040], "l1": [94, 2744640, 2745204, 2745580, 396, 2745956] },
  { "id": "treeg", "name": "Garden tree", "mat": "leaf", "col": "t", "d": [2, 5.2, 2.043], "s": 3.985, "tr": 0.588, "l0": [1556, 2746748, 2756084, 2762308, 4320, 2768532], "l1": [118, 2777172, 2777880, 2778352, 492, 2778824] },
  { "id": "treer", "name": "Round tree", "mat": "leaf", "col": "t", "d": [4.238, 5.2, 4.006], "s": 4.826, "tr": 0.254, "l0": [2006, 2779808, 2791844, 2799868, 5778, 2807892], "l1": [135, 2819448, 2820260, 2820800, 642, 2821340] },
  { "id": "treeo", "name": "Oak tree", "mat": "leaf", "col": "t", "d": [5.741, 7.2, 5.887], "s": 6.722, "tr": 0.411, "l0": [2627, 2822624, 2838388, 2848896, 7578, 2859404], "l1": [178, 2874560, 2875628, 2876340, 846, 2877052] },
  { "id": "treep", "name": "Pine tree", "mat": "leaf", "col": "t", "d": [5.108, 7.4, 4.917], "s": 6.553, "tr": 2.278, "l0": [1982, 2878744, 2890636, 2898564, 8670, 2906492], "l1": [269, 2923832, 2925448, 2926524, 1080, 2927600] },
  { "id": "palm", "name": "Palm tree", "mat": "leaf", "col": "t", "d": [5.896, 6.8, 5.725], "s": 6.461, "tr": 0.457, "l0": [1115, 2929760, 2936452, 2940912, 4482, 2945372], "l1": [488, 2954336, 2957264, 2959216, 1284, 2961168] },
  { "id": "sedan", "name": "Car", "mat": "metal", "col": "b", "d": [2.252, 1.63, 4.7], "s": 3.642, "tr": 0, "l0": [3258, 2963736, 2983284, 2996316, 11172, 3009348], "l1": [964, 3031692, 3037476, 3041332, 2916, 3045188] },
  { "id": "taxi", "name": "Taxi", "mat": "metal", "col": "b", "d": [2.252, 1.832, 4.7], "s": 3.693, "tr": 0, "l0": [3882, 3051020, 3074312, 3089840, 14604, 3105368], "l1": [1012, 3134576, 3140648, 3144696, 3084, 3148744] },
  { "id": "police", "name": "Police car", "mat": "metal", "col": "b", "d": [2.252, 1.776, 4.7], "s": 3.68, "tr": 0, "l0": [3706, 3154912, 3177148, 3191972, 12864, 3206796], "l1": [1098, 3232524, 3239112, 3243504, 3636, 3247896] },
  { "id": "hatch", "name": "Hatchback", "mat": "metal", "col": "b", "d": [2.309, 1.734, 4.2], "s": 3.381, "tr": 0, "l0": [3258, 3255168, 3274716, 3287748, 11172, 3300780], "l1": [964, 3323124, 3328908, 3332764, 2916, 3336620] },
  { "id": "wagoncar", "name": "Family car", "mat": "metal", "col": "b", "d": [2.205, 1.98, 4.7], "s": 3.719, "tr": 0, "l0": [3452, 3342452, 3363164, 3376972, 12084, 3390780], "l1": [1084, 3414948, 3421452, 3425788, 3468, 3430124] },
  { "id": "compact", "name": "Compact car", "mat": "metal", "col": "b", "d": [2.135, 1.714, 3.7], "s": 3.042, "tr": 0, "l0": [3254, 3437060, 3456584, 3469600, 11172, 3482616], "l1": [966, 3504960, 3510756, 3514620, 2916, 3518484] },
  { "id": "carp", "name": "Purple car", "mat": "metal", "col": "b", "d": [2.252, 1.64, 4.7], "s": 3.645, "tr": 0, "l0": [3466, 3524316, 3545112, 3558976, 12372, 3572840], "l1": [992, 3597584, 3603536, 3607504, 3036, 3611472] },
  { "id": "carg", "name": "Green car", "mat": "metal", "col": "b", "d": [2.252, 1.63, 4.7], "s": 3.642, "tr": 0, "l0": [3258, 3617544, 3637092, 3650124, 11172, 3663156], "l1": [964, 3685500, 3691284, 3695140, 2916, 3698996] },
  { "id": "van", "name": "Delivery van", "mat": "metal", "col": "b", "d": [2.449, 2.698, 5.9], "s": 4.645, "tr": 0, "l0": [3494, 3704828, 3725792, 3739768, 11364, 3753744], "l1": [834, 3776472, 3781476, 3784812, 2784, 3788148] },
  { "id": "ambulance", "name": "Ambulance", "mat": "metal", "col": "b", "d": [2.449, 2.824, 5.9], "s": 4.671, "tr": 0, "l0": [3534, 3793716, 3814920, 3829056, 11580, 3843192], "l1": [882, 3866352, 3871644, 3875172, 3048, 3878700] },
  { "id": "firetruck", "name": "Fire truck", "mat": "metal", "col": "b", "d": [2.426, 2.886, 7.3], "s": 5.505, "tr": 0, "l0": [4934, 3884796, 3914400, 3934136, 17964, 3953872], "l1": [1170, 3989800, 3996820, 4001500, 4596, 4006180] },
  { "id": "garbage", "name": "Garbage truck", "mat": "metal", "col": "b", "d": [2.432, 2.888, 6.9], "s": 5.273, "tr": 0, "limbs": [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [-4e-3, 1.048, 0.744], [0, 0, 0]], "l0": [4745, 4015372, 4043844, 4062824, 14922, 4081804], "l1": [944, 4111648, 4117312, 4121088, 3384, 4124864] },
  { "id": "pickup", "name": "Pickup", "mat": "metal", "col": "b", "d": [2.241, 2.066, 5.4], "s": 4.162, "tr": 0, "l0": [3592, 4131632, 4153184, 4167552, 11664, 4181920], "l1": [834, 4205248, 4210252, 4213588, 2592, 4216924] },
  { "id": "monster", "name": "Monster truck", "mat": "metal", "col": "b", "d": [3.372, 3.036, 5], "s": 4.357, "tr": 0, "l0": [4858, 4222108, 4251256, 4270688, 19524, 4290120], "l1": [1024, 4329168, 4335312, 4339408, 2940, 4343504] },
  { "id": "bus", "name": "City bus", "mat": "metal", "col": "b", "d": [2.883, 2.83, 8.901], "s": 6.536, "tr": 0, "l0": [5512, 4349384, 4382456, 4404504, 16224, 4426552], "l1": [880, 4459e3, 4464280, 4467800, 3948, 4471320] },
  { "id": "schoolbus", "name": "School bus", "mat": "metal", "col": "b", "d": [2.786, 2.764, 8.601], "s": 6.323, "tr": 0, "l0": [5664, 4479216, 4513200, 4535856, 17088, 4558512], "l1": [908, 4592688, 4598136, 4601768, 4068, 4605400] },
  { "id": "container", "name": "Container", "mat": "metal", "col": "b", "d": [3.03, 2.424, 6.06], "s": 4.802, "tr": 0, "l0": [970, 4613536, 4619356, 4623236, 2520, 4627116], "l1": [400, 4632156, 4634556, 4636156, 480, 4637756] },
  { "id": "containerb", "name": "Blue container", "mat": "metal", "col": "b", "d": [3.03, 2.424, 6.06], "s": 4.802, "tr": 0, "l0": [910, 4638716, 4644176, 4647816, 2520, 4651456], "l1": [392, 4656496, 4658848, 4660416, 480, 4661984] },
  { "id": "containerg", "name": "Green container", "mat": "metal", "col": "b", "d": [3.03, 2.424, 6.06], "s": 4.802, "tr": 0, "l0": [936, 4662944, 4668560, 4672304, 2520, 4676048], "l1": [392, 4681088, 4683440, 4685008, 480, 4686576] },
  { "id": "yacht", "name": "Yacht", "mat": "plastic", "col": "b", "d": [6.206, 3.387, 8.1], "s": 6.821, "tr": 0, "l0": [1225, 4687536, 4694888, 4699788, 2616, 4704688], "l1": [523, 4709920, 4713060, 4715152, 702, 4717244] },
  { "id": "sailboat", "name": "Sailboat", "mat": "wood", "col": "b", "d": [2.637, 7, 5.569], "s": 5.842, "tr": 0, "l0": [2341, 4718648, 4732696, 4742060, 6558, 4751424], "l1": [935, 4764540, 4770152, 4773892, 1158, 4777632] },
  { "id": "billboard", "name": "Billboard", "mat": "metal", "col": "u", "d": [5, 5, 2.381], "s": 4.452, "tr": 0, "l0": [536, 4779948, 4783164, 4785308, 2634, 4787452], "l1": [176, 4792720, 4793776, 4794480, 378, 4795184] },
  { "id": "eventtent", "name": "Event tent", "mat": "soft", "col": "u", "d": [5, 3.5, 5], "s": 4.72, "tr": 0, "l0": [360, 4795940, 4798100, 4799540, 1044, 4800980], "l1": [144, 4803068, 4803932, 4804508, 258, 4805084] },
  { "id": "watertower", "name": "Water tank", "mat": "wood", "col": "b", "d": [3.872, 5.2, 3.872], "s": 4.736, "tr": 0, "l0": [1105, 4805600, 4812232, 4816652, 3816, 4821072], "l1": [286, 4828704, 4830420, 4831564, 438, 4832708] },
  { "id": "crane", "name": "Crane", "mat": "metal", "col": "t", "d": [4.082, 7.531, 7.8], "s": 7.006, "tr": 2.041, "limbs": [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 6.365, 2.437], [0, 0, 0]], "l0": [2613, 4833584, 4849264, 4859716, 8337, 4870168], "l1": [800, 4886844, 4891644, 4894844, 1338, 4898044] },
  { "id": "housea", "name": "Bungalow", "mat": "stone", "col": "b", "d": [9.6, 5.111, 6.726], "s": 8.255, "tr": 0, "l0": [5656, 4900720, 4934656, 4957280, 20304, 4979904], "l1": [1486, 5020512, 5029428, 5035372, 6168, 5041316] },
  { "id": "houseb", "name": "Cottage", "mat": "stone", "col": "b", "d": [7.242, 8.6, 7.574], "s": 8.192, "tr": 0, "l0": [7158, 5053652, 5096600, 5125232, 22704, 5153864], "l1": [1672, 5199272, 5209304, 5215992, 6744, 5222680] },
  { "id": "housec", "name": "Family house", "mat": "stone", "col": "b", "d": [9.9, 5.304, 6.865], "s": 8.508, "tr": 0, "l0": [5672, 5236168, 5270200, 5292888, 20868, 5315576], "l1": [1462, 5357312, 5366084, 5371932, 5940, 5377780] },
  { "id": "housed", "name": "House", "mat": "stone", "col": "b", "d": [8.9, 6.424, 8.185], "s": 8.332, "tr": 0, "l0": [4460, 5389660, 5416420, 5434260, 15948, 5452100], "l1": [1168, 5483996, 5491004, 5495676, 4644, 5500348] },
  { "id": "housee", "name": "Two-story house", "mat": "stone", "col": "b", "d": [8.778, 9.3, 8.271], "s": 9.036, "tr": 0, "l0": [7158, 5509636, 5552584, 5581216, 22704, 5609848], "l1": [1672, 5655256, 5665288, 5671976, 6744, 5678664] },
  { "id": "housef", "name": "Big house", "mat": "stone", "col": "b", "d": [10.4, 8.24, 7.348], "s": 9.486, "tr": 0, "l0": [8354, 5692152, 5742276, 5775692, 27060, 5809108], "l1": [1990, 5863228, 5875168, 5883128, 8268, 5891088] },
  { "id": "shopa", "name": "Corner shop", "mat": "stone", "col": "b", "d": [8.6, 7.849, 9.338], "s": 8.956, "tr": 0, "l0": [6990, 5907624, 5949564, 5977524, 23256, 6005484], "l1": [1219, 6051996, 6059312, 6064188, 4380, 6069064] },
  { "id": "shopb", "name": "Flats", "mat": "stone", "col": "b", "d": [8.3, 10.496, 7.603], "s": 9.606, "tr": 0, "l0": [9514, 6077824, 6134908, 6172964, 29148, 6211020], "l1": [1579, 6269316, 6278792, 6285108, 5688, 6291424] },
  { "id": "shopc", "name": "Town house", "mat": "stone", "col": "b", "d": [7.6, 12.176, 7.301], "s": 10.476, "tr": 0, "l0": [10028, 6302800, 6362968, 6403080, 31254, 6443192], "l1": [1844, 6505700, 6516764, 6524140, 6480, 6531516] },
  { "id": "shopd", "name": "Apartments", "mat": "stone", "col": "b", "d": [8.8, 13.26, 7.712], "s": 11.457, "tr": 0, "l0": [15266, 6544476, 6636072, 6697136, 43236, 6758200], "l1": [2371, 6844672, 6858900, 6868384, 8508, 6877868] },
  { "id": "officea", "name": "Office", "mat": "stone", "col": "b", "d": [7.244, 12, 8.073], "s": 10.443, "tr": 0, "l0": [1438, 6894884, 6903512, 6909264, 6114, 6915016], "l1": [1554, 6927244, 6936568, 6942784, 3258, 6949e3] },
  { "id": "officeb", "name": "Bank", "mat": "stone", "col": "b", "d": [7.244, 12, 7.898], "s": 10.411, "tr": 0, "l0": [1424, 6955516, 6964060, 6969756, 6114, 6975452], "l1": [1554, 6987680, 6997004, 7003220, 3258, 7009436] },
  { "id": "mill", "name": "Windmill", "mat": "wood", "col": "b", "d": [9.199, 12.018, 6.776], "s": 10.55, "tr": 0, "l0": [6380, 7015952, 7054232, 7079752, 12543, 7105272], "l1": [2930, 7130360, 7147940, 7159660, 3618, 7171380] },
  { "id": "towera", "name": "Skyscraper", "mat": "stone", "col": "b", "d": [9.034, 21.6, 9.883], "s": 17.024, "tr": 0, "l0": [2228, 7178616, 7191984, 7200896, 10218, 7209808], "l1": [2341, 7230244, 7244292, 7253656, 5124, 7263020] },
  { "id": "towerb", "name": "Big tower", "mat": "stone", "col": "b", "d": [6.75, 24.7, 7.454], "s": 17.726, "tr": 0, "l0": [2932, 7273268, 7290860, 7302588, 14046, 7314316], "l1": [3229, 7342408, 7361784, 7374700, 7128, 7387616] },
  { "id": "ramp", "name": "Skate ramp", "mat": "wood", "col": "r", "d": [5, 2.235, 9], "s": 6.825, "tr": 0, "l0": [504, 7401872, 7404896, 7406912, 1368, 7408928], "l1": [237, 7411664, 7413088, 7414036, 312, 7414984] },
  { "id": "rampb", "name": "Big ramp", "mat": "wood", "col": "r", "d": [6.5, 2.707, 11], "s": 8.392, "tr": 0, "l0": [504, 7415608, 7418632, 7420648, 1368, 7422664], "l1": [237, 7425400, 7426824, 7427772, 312, 7428720] },
  { "id": "spring", "name": "Jump pad", "mat": "plastic", "col": "n", "d": [1.455, 0.8, 1.455], "s": 1.323, "tr": 0, "l0": [1596, 7429344, 7438920, 7445304, 6573, 7451688], "l1": [575, 7464836, 7468288, 7470588, 1557, 7472888] },
  { "id": "qbox", "name": "Power-up", "mat": "plastic", "col": "n", "d": [0.559, 0.5, 0.559], "s": 0.549, "tr": 0, "l0": [428, 7476004, 7478572, 7480284, 1980, 7481996], "l1": [180, 7485956, 7487036, 7487756, 492, 7488476] },
  { "id": "cloud", "name": "Cloud", "mat": "soft", "col": "n", "d": [14, 7.552, 8.702], "s": 11.863, "tr": 0, "l0": [2971, 7489460, 7507288, 7519172, 9600, 7531056], "l1": [1100, 7550256, 7556856, 7561256, 2016, 7565656] },
  { "id": "cloudb", "name": "Cloud", "mat": "soft", "col": "n", "d": [9, 7.082, 6.898], "s": 8.302, "tr": 0, "l0": [1859, 7569688, 7580844, 7588280, 6528, 7595716], "l1": [601, 7608772, 7612380, 7614784, 1098, 7617188] },
  { "id": "p1", "name": "Lady", "mat": "human", "col": "b", "d": [1.558, 1.9, 0.869], "s": 1.635, "tr": 0, "limbs": [[0, 0, 0], [0.154, 0.622, 3e-3], [-0.154, 0.622, 3e-3], [0.271, 0.911, 3e-3], [-0.271, 0.911, 3e-3], [0, 1.092, 3e-3]], "l0": [2429, 7619384, 7633960, 7643676, 11736, 7653392], "l1": [665, 7676864, 7680856, 7683516, 2460, 7686176] },
  { "id": "p2", "name": "Builder", "mat": "human", "col": "b", "d": [1.502, 1.95, 1.046], "s": 1.701, "tr": 0, "limbs": [[0, 0, 0], [0.148, 0.599, -0.028], [-0.148, 0.599, -0.028], [0.261, 0.878, -0.028], [-0.261, 0.878, -0.028], [0, 1.053, -0.028]], "l0": [2740, 7691096, 7707536, 7718496, 13077, 7729456], "l1": [849, 7755612, 7760708, 7764104, 2892, 7767500] },
  { "id": "p3", "name": "Businessman", "mat": "human", "col": "b", "d": [1.536, 1.9, 0.848], "s": 1.626, "tr": 0, "limbs": [[0, 0, 0], [0.151, 0.613, -2e-3], [-0.151, 0.613, -2e-3], [0.267, 0.898, -2e-3], [-0.267, 0.898, -2e-3], [0, 1.076, -2e-3]], "l0": [2199, 7773284, 7786480, 7795276, 10656, 7804072], "l1": [643, 7825384, 7829244, 7831816, 2376, 7834388] },
  { "id": "p4", "name": "Bearded man", "mat": "human", "col": "b", "d": [1.536, 1.9, 0.848], "s": 1.626, "tr": 0, "limbs": [[0, 0, 0], [0.151, 0.613, -2e-3], [-0.151, 0.613, -2e-3], [0.267, 0.898, -2e-3], [-0.267, 0.898, -2e-3], [0, 1.076, -2e-3]], "l0": [2297, 7839140, 7852924, 7862112, 10920, 7871300], "l1": [667, 7893140, 7897144, 7899812, 2304, 7902480] },
  { "id": "p5", "name": "Man with glasses", "mat": "human", "col": "b", "d": [1.536, 1.9, 0.848], "s": 1.626, "tr": 0, "limbs": [[0, 0, 0], [0.151, 0.613, -2e-3], [-0.151, 0.613, -2e-3], [0.267, 0.898, -2e-3], [-0.267, 0.898, -2e-3], [0, 1.076, -2e-3]], "l0": [2473, 7907088, 7921928, 7931820, 12096, 7941712], "l1": [792, 7965904, 7970656, 7973824, 2886, 7976992] },
  { "id": "p6", "name": "Police officer", "mat": "human", "col": "b", "d": [1.536, 1.9, 1.096], "s": 1.687, "tr": 0, "limbs": [[0, 0, 0], [0.151, 0.613, -0.024], [-0.151, 0.613, -0.024], [0.267, 0.898, -0.024], [-0.267, 0.898, -0.024], [0, 1.076, -0.024]], "l0": [2655, 7982764, 7998696, 8009316, 12855, 8019936], "l1": [813, 8045648, 8050528, 8053780, 2886, 8057032] },
  { "id": "p7", "name": "Scientist", "mat": "human", "col": "b", "d": [1.522, 1.9, 0.84], "s": 1.622, "tr": 0, "limbs": [[0, 0, 0], [0.15, 0.608, -2e-3], [-0.15, 0.608, -2e-3], [0.265, 0.89, -2e-3], [-0.265, 0.89, -2e-3], [0, 1.067, -2e-3]], "l0": [2999, 8062804, 8080800, 8092796, 14232, 8104792], "l1": [1112, 8133256, 8139928, 8144376, 4062, 8148824] },
  { "id": "p8", "name": "Cool lady", "mat": "human", "col": "b", "d": [1.444, 1.9, 0.805], "s": 1.601, "tr": 0, "limbs": [[0, 0, 0], [0.142, 0.576, 2e-3], [-0.142, 0.576, 2e-3], [0.251, 0.844, 2e-3], [-0.251, 0.844, 2e-3], [0, 1.012, 2e-3]], "l0": [2439, 8156948, 8171584, 8181340, 11472, 8191096], "l1": [689, 8214040, 8218176, 8220932, 2388, 8223688] },
  { "id": "p9", "name": "Redhead", "mat": "human", "col": "b", "d": [1.558, 1.9, 1.235], "s": 1.72, "tr": 0, "limbs": [[0, 0, 0], [0.154, 0.622, 0.186], [-0.154, 0.622, 0.186], [0.271, 0.911, 0.186], [-0.271, 0.911, 0.186], [0, 1.092, 0.186]], "l0": [2286, 8228464, 8242180, 8251324, 10935, 8260468], "l1": [640, 8282340, 8286180, 8288740, 2250, 8291300] },
  { "id": "p10", "name": "Skater boy", "mat": "human", "col": "b", "d": [1.526, 1.9, 1.091], "s": 1.684, "tr": 0, "limbs": [[0, 0, 0], [0.15, 0.609, -0.103], [-0.15, 0.609, -0.103], [0.266, 0.892, -0.103], [-0.266, 0.892, -0.103], [0, 1.069, -0.103]], "l0": [2351, 8295800, 8309908, 8319312, 11607, 8328716], "l1": [633, 8351932, 8355732, 8358264, 2352, 8360796] },
  { "id": "p11", "name": "Skater girl", "mat": "human", "col": "b", "d": [1.558, 1.9, 0.869], "s": 1.635, "tr": 0, "limbs": [[0, 0, 0], [0.154, 0.622, 2e-3], [-0.154, 0.622, 2e-3], [0.271, 0.911, 2e-3], [-0.271, 0.911, 2e-3], [0, 1.092, 2e-3]], "l0": [2537, 8365500, 8380724, 8390872, 12024, 8401020], "l1": [710, 8425068, 8429328, 8432168, 2478, 8435008] },
  { "id": "p12", "name": "Shop assistant", "mat": "human", "col": "b", "d": [1.444, 1.9, 0.805], "s": 1.601, "tr": 0, "limbs": [[0, 0, 0], [0.142, 0.576, 2e-3], [-0.142, 0.576, 2e-3], [0.251, 0.844, 2e-3], [-0.251, 0.844, 2e-3], [0, 1.012, 2e-3]], "l0": [2367, 8439964, 8454168, 8463636, 11556, 8473104], "l1": [607, 8496216, 8499860, 8502288, 2232, 8504716] },
  { "id": "p13", "name": "Farmer", "mat": "human", "col": "b", "d": [1.547, 1.95, 1.36], "s": 1.775, "tr": 0, "limbs": [[0, 0, 0], [0.152, 0.617, 0], [-0.152, 0.617, 0], [0.269, 0.904, 0], [-0.269, 0.904, 0], [0, 1.084, 0]], "l0": [3031, 8509180, 8527368, 8539492, 13455, 8551616], "l1": [1016, 8578528, 8584624, 8588688, 3273, 8592752] },
  { "id": "c_dog", "name": "Biscuit", "mat": "animal", "col": "n", "d": [0.917, 0.74, 0.917], "s": 0.885, "tr": 0, "limbs": [[0, 0, 0], [0.135, 0.135, 0.092], [-0.135, 0.135, 0.092], [0.286, 0.353, 0.126], [-0.286, 0.353, 0.126], [0, 0.42, 0.075]], "l0": [1543, 8599300, 8608560, 8614732, 8562, 8620904], "l1": [180, 8638028, 8639108, 8639828, 732, 8640548] },
  { "id": "c_cat", "name": "Smokey", "mat": "animal", "col": "n", "d": [0.823, 0.8, 0.8], "s": 0.815, "tr": 0, "limbs": [[0, 0, 0], [0.121, 0.121, 0.094], [-0.121, 0.121, 0.094], [0.257, 0.317, 0.124], [-0.257, 0.317, 0.124], [0, 0.377, 0.079]], "l0": [2341, 8642012, 8656060, 8665424, 9372, 8674788], "l1": [350, 8693532, 8695632, 8697032, 1116, 8698432] },
  { "id": "c_chick", "name": "Pip", "mat": "animal", "col": "n", "d": [0.718, 0.66, 0.541], "s": 0.677, "tr": 0, "limbs": [[0, 0, 0], [0.105, 0.105, -0.012], [-0.105, 0.105, -0.012], [0.224, 0.277, 0.014], [-0.224, 0.277, 0.014], [0, 0.329, -0.025]], "l0": [1211, 8700664, 8707932, 8712776, 6144, 8717620], "l1": [237, 8729908, 8731332, 8732280, 780, 8733228] },
  { "id": "c_pig", "name": "Truffle", "mat": "animal", "col": "n", "d": [0.819, 0.72, 0.733], "s": 0.787, "tr": 0, "limbs": [[0, 0, 0], [0.12, 0.12, 0.065], [-0.12, 0.12, 0.065], [0.255, 0.315, 0.095], [-0.255, 0.315, 0.095], [0, 0.376, 0.05]], "l0": [1698, 8734788, 8744976, 8751768, 7788, 8758560], "l1": [483, 8774136, 8777036, 8778968, 1380, 8780900] },
  { "id": "c_bunny", "name": "Clover", "mat": "animal", "col": "n", "d": [0.828, 0.95, 0.685], "s": 0.882, "tr": 0, "limbs": [[0, 0, 0], [0.121, 0.121, 0.034], [-0.121, 0.121, 0.034], [0.258, 0.319, 0.064], [-0.258, 0.319, 0.064], [0, 0.38, 0.019]], "l0": [1493, 8783660, 8792620, 8798592, 8226, 8804564], "l1": [278, 8821016, 8822684, 8823796, 1224, 8824908] },
  { "id": "c_cow", "name": "Moo", "mat": "animal", "col": "n", "d": [0.887, 0.8, 0.87], "s": 0.87, "tr": 0, "limbs": [[0, 0, 0], [0.13, 0.13, 0.098], [-0.13, 0.13, 0.098], [0.277, 0.342, 0.13], [-0.277, 0.342, 0.13], [0, 0.407, 0.081]], "l0": [1856, 8827356, 8838492, 8845916, 9810, 8853340], "l1": [276, 8872960, 8874616, 8875720, 996, 8876824] },
  { "id": "c_monkey", "name": "Coco", "mat": "animal", "col": "n", "d": [0.832, 0.74, 0.828], "s": 0.815, "tr": 0, "limbs": [[0, 0, 0], [0.122, 0.122, 0.085], [-0.122, 0.122, 0.085], [0.259, 0.32, 0.116], [-0.259, 0.32, 0.116], [0, 0.381, 0.07]], "l0": [1754, 8878816, 8889340, 8896356, 9768, 8903372], "l1": [222, 8922908, 8924240, 8925128, 924, 8926016] },
  { "id": "c_parrot", "name": "Rio", "mat": "animal", "col": "n", "d": [0.795, 0.78, 0.835], "s": 0.819, "tr": 0, "limbs": [[0, 0, 0], [0.117, 0.117, 0.056], [-0.117, 0.117, 0.056], [0.248, 0.306, 0.086], [-0.248, 0.306, 0.086], [0, 0.365, 0.042]], "l0": [1535, 8927864, 8937076, 8943216, 7512, 8949356], "l1": [355, 8964380, 8966512, 8967932, 1206, 8969352] },
  { "id": "c_eleph", "name": "Peanut", "mat": "animal", "col": "n", "d": [1.012, 0.72, 0.812], "s": 0.926, "tr": 0, "limbs": [[0, 0, 0], [0.131, 0.131, -0.085], [-0.131, 0.131, -0.085], [0.278, 0.344, -0.052], [-0.278, 0.344, -0.052], [0, 0.409, -0.101]], "l0": [1554, 8971764, 8981088, 8987304, 8232, 8993520], "l1": [262, 9009984, 9011556, 9012604, 924, 9013652] },
  { "id": "c_tiger", "name": "Rajah", "mat": "animal", "col": "n", "d": [0.854, 0.74, 0.854], "s": 0.834, "tr": 0, "limbs": [[0, 0, 0], [0.125, 0.125, 0.086], [-0.125, 0.125, 0.086], [0.266, 0.329, 0.117], [-0.266, 0.329, 0.117], [0, 0.392, 0.07]], "l0": [2379, 9015500, 9029776, 9039292, 10200, 9048808], "l1": [187, 9069208, 9070332, 9071080, 762, 9071828] },
  { "id": "c_lion", "name": "Goldie", "mat": "animal", "col": "n", "d": [0.87, 0.84, 0.87], "s": 0.865, "tr": 0, "limbs": [[0, 0, 0], [0.128, 0.128, 0.087], [-0.128, 0.128, 0.087], [0.271, 0.335, 0.119], [-0.271, 0.335, 0.119], [0, 0.399, 0.071]], "l0": [2221, 9073352, 9086680, 9095564, 12462, 9104448], "l1": [278, 9129372, 9131040, 9132152, 1152, 9133264] },
  { "id": "c_robot", "name": "Bolt", "mat": "metal", "col": "n", "d": [0.608, 0.8, 0.281], "s": 0.658, "tr": 0, "limbs": [[0, 0, 0], [0.07, 0.21, -8e-3], [-0.07, 0.21, -8e-3], [0.133, 0.335, -8e-3], [-0.133, 0.335, -8e-3], [0, 0.419, -8e-3]], "l0": [1146, 9135568, 9142444, 9147028, 6024, 9151612], "l1": [408, 9163660, 9166108, 9167740, 1872, 9169372] },
  { "id": "c_alien", "name": "Zib", "mat": "human", "col": "n", "d": [0.545, 0.84, 0.354], "s": 0.692, "tr": 0, "limbs": [[0, 0, 0], [0.056, 0.192, -0.016], [-0.06, 0.192, -0.016], [0.094, 0.315, -0.016], [-0.098, 0.315, -0.016], [-2e-3, 0.377, -0.016]], "l0": [1379, 9173116, 9181392, 9186908, 6552, 9192424], "l1": [377, 9205528, 9207792, 9209300, 1290, 9210808] },
  { "id": "c_ghost", "name": "Boo", "mat": "soft", "col": "n", "d": [0.825, 0.74, 0.605], "s": 0.771, "tr": 0, "limbs": [[0, 0, 0], [0.085, 0.068, 0], [-0.085, 0.068, 0], [0.238, 0.408, 0], [-0.238, 0.408, 0], [0, 0.493, 0]], "l0": [680, 9213388, 9217468, 9220188, 3612, 9222908], "l1": [169, 9230132, 9231148, 9231824, 732, 9232500] },
  { "id": "c_pirate", "name": "Captain Salt", "mat": "human", "col": "n", "d": [0.665, 0.84, 0.38], "s": 0.718, "tr": 0, "limbs": [[0, 0, 0], [0.066, 0.265, 6e-3], [-0.066, 0.265, 6e-3], [0.116, 0.389, 6e-3], [-0.116, 0.389, 6e-3], [0, 0.466, 6e-3]], "l0": [2807, 9233964, 9250808, 9262036, 12807, 9273264], "l1": [879, 9298880, 9304156, 9307672, 2898, 9311188] },
  { "id": "c_knight", "name": "Sir Tin", "mat": "metal", "col": "n", "d": [0.612, 0.861, 0.385], "s": 0.724, "tr": 0, "limbs": [[0, 0, 0], [0.06, 0.244, 8e-3], [-0.06, 0.244, 8e-3], [0.106, 0.358, 8e-3], [-0.106, 0.358, 8e-3], [0, 0.429, 8e-3]], "l0": [2343, 9316984, 9331044, 9340416, 10755, 9349788], "l1": [689, 9371300, 9375436, 9378192, 2364, 9380948] },
  { "id": "c_vamp", "name": "Count Roll", "mat": "human", "col": "n", "d": [0.663, 0.82, 0.448], "s": 0.722, "tr": 0, "limbs": [[0, 0, 0], [0.065, 0.264, 0.041], [-0.065, 0.264, 0.041], [0.115, 0.387, 0.041], [-0.115, 0.387, 0.041], [0, 0.464, 0.041]], "l0": [2489, 9385676, 9400612, 9410568, 11628, 9420524], "l1": [865, 9443780, 9448972, 9452432, 3240, 9455892] },
  { "id": "c_skel", "name": "Rattles", "mat": "stone", "col": "n", "d": [0.614, 0.8, 0.34], "s": 0.676, "tr": 0, "limbs": [[0, 0, 0], [0.056, 0.216, -7e-3], [-0.06, 0.216, -7e-3], [0.098, 0.371, -7e-3], [-0.103, 0.371, -7e-3], [-2e-3, 0.441, -7e-3]], "l0": [1792, 9462372, 9473124, 9480292, 9420, 9487460], "l1": [442, 9506300, 9508952, 9510720, 1722, 9512488] },
  { "id": "c_astro", "name": "Nova", "mat": "metal", "col": "n", "d": [0.638, 0.86, 0.388], "s": 0.729, "tr": 0, "limbs": [[0, 0, 0], [0.073, 0.222, -0.011], [-0.073, 0.222, -0.011], [0.125, 0.354, -0.011], [-0.125, 0.354, -0.011], [0, 0.442, -0.011]], "l0": [1732, 9515932, 9526324, 9533252, 9018, 9540180], "l1": [614, 9558216, 9561900, 9564356, 2244, 9566812] },
  { "id": "machine", "name": "Capsule machine", "mat": "glass", "col": "n", "d": [0.637, 1.35, 0.64], "s": 1.085, "tr": 0, "l0": [2480, 9571300, 9586180, 9596100, 13695, 9606020], "l1": [555, 9633412, 9636744, 9638964, 1716, 9641184] },
  { "id": "gem", "name": "Gem", "mat": "glass", "col": "n", "d": [0.677, 0.42, 0.677], "s": 0.627, "tr": 0, "l0": [81, 9644616, 9645104, 9645428, 96, 9645752], "l1": [81, 9645944, 9646432, 9646756, 96, 9647080] }
];

// ../game/js/town.js
var TOWN = { "I": [[113, 0, 0, 0, 0], [41, 4.6, 0, 0, 0.074], [42, 4.499, 0, 0.956, 0.389], [43, 4.202, 0, 1.871, 6.138], [41, 3.722, 0, 2.704, 4.392], [42, 3.078, 0, 3.418, 3.276], [43, 2.3, 0, 3.984, 2.548], [41, 1.422, 0, 4.375, 2.929], [42, 0.481, 0, 4.575, 1.507], [43, -0.481, 0, 4.575, 3.477], [41, -1.421, 0, 4.375, 4.585], [42, -2.3, 0, 3.984, 1.62], [43, -3.078, 0, 3.419, 0.98], [41, -3.721, 0, 2.704, 4.801], [42, -4.202, 0, 1.871, 3.257], [43, -4.499, 0, 0.957, 1.239], [41, -4.6, 0, 0, 2.312], [42, -4.5, 0, -0.956, 1.842], [43, -4.203, 0, -1.871, 3.36], [41, -3.722, 0, -2.703, 1.862], [42, -3.078, 0, -3.418, 6.144], [43, -2.3, 0, -3.983, 1.555], [41, -1.422, 0, -4.375, 5.515], [42, -0.481, 0, -4.575, 1.199], [43, 0.48, 0, -4.575, 0.903], [41, 1.421, 0, -4.375, 0.972], [42, 2.299, 0, -3.984, 1.828], [43, 3.077, 0, -3.419, 3.442], [41, 3.721, 0, -2.704, 4.787], [42, 4.202, 0, -1.872, 0.468], [43, 4.499, 0, -0.957, 5.736], [76, 8.2, 0, 0, -1.571], [76, 5.798, 0, 5.798, -2.356], [76, 0, 0, 8.2, -3.142], [76, -5.798, 0, 5.799, -3.927], [76, -8.2, 0, 1e-3, -4.712], [76, -5.799, 0, -5.798, -5.498], [76, -1e-3, 0, -8.2, -6.283], [76, 5.797, 0, -5.799, -7.068], [18, 6.4, 0, 0, 3.479], [18, 5.766, 0, 2.777, 3.906], [18, 3.99, 0, 5.004, 4.273], [18, 1.424, 0, 6.239, 6.069], [18, -1.424, 0, 6.24, 3.923], [18, -3.99, 0, 5.004, 5.788], [18, -5.766, 0, 2.777, 5.2], [18, -6.4, 0, 1e-3, 0.251], [18, -5.766, 0, -2.776, 1.099], [18, -3.991, 0, -5.003, 2.243], [18, -1.425, 0, -6.239, 2.672], [18, 1.423, 0, -6.24, 0.127], [18, 3.99, 0, -5.004, 0.554], [18, 5.766, 0, -2.778, 4.825], [86, -22, 0, -8.5, 2.318], [49, -20.25, 0, -8.5, 2.681], [49, -22.875, 0, -6.984, 2.945], [49, -22.875, 0, -10.015, 5.945], [9, -19.4, 0, -8.5, 2.077], [9, -21.196, 0, -6.027, 2.239], [9, -24.103, 0, -6.972, 0.872], [9, -24.104, 0, -10.028, 0.837], [9, -21.197, 0, -10.973, 5.737], [89, -16.6, 0, -9.6, 2.026], [1, -16.584, 0.84, -9.957, 2.115, 62], [11, -16.299, 0.84, -9.408, 0.274, 62], [8, -16.917, 0.84, -9.436, 4.297, 62], [49, -14.85, 0, -9.6, 5.789], [49, -17.475, 0, -8.084, 3.442], [49, -17.475, 0, -11.115, 5.193], [9, -14, 0, -9.6, 0.735], [13, -15.796, 0, -7.127, 3.33], [9, -18.703, 0, -8.072, 4.079], [13, -18.704, 0, -11.128, 5.599], [9, -15.797, 0, -12.073, 6.035], [87, -19, 0, -4.3, 5.265], [49, -17.25, 0, -4.3, 3.734], [49, -19.875, 0, -2.784, 6.056], [49, -19.875, 0, -5.815, 6.079], [8, -16.4, 0, -4.3, 0.036], [11, -18.196, 0, -1.827, 3.242], [8, -21.103, 0, -2.772, 2.061], [11, -21.104, 0, -5.828, 4.551], [8, -18.197, 0, -6.773, 3.452], [86, 14, 0, -8.5, 4.746], [49, 15.75, 0, -8.5, 6.138], [49, 13.125, 0, -6.984, 3.503], [49, 13.125, 0, -10.015, 5.172], [4, 16.6, 0, -8.5, 4.64], [9, 14.804, 0, -6.027, 3.466], [4, 11.897, 0, -6.972, 1.963], [9, 11.896, 0, -10.028, 1.488], [4, 14.803, 0, -10.973, 0.059], [89, 19.4, 0, -9.6, 0.151], [13, 19.735, 0.84, -9.478, 3.96, 92], [11, 19.127, 0.84, -9.37, 0.09, 92], [11, 19.338, 0.84, -9.951, 3.887, 92], [49, 21.15, 0, -9.6, 3.738], [49, 18.525, 0, -8.084, 4.504], [49, 18.525, 0, -11.115, 6.251], [2, 22, 0, -9.6, 4.084], [13, 20.204, 0, -7.127, 5.057], [2, 17.297, 0, -8.072, 3.923], [13, 17.296, 0, -11.128, 5.216], [2, 20.203, 0, -12.073, 0.874], [87, 17, 0, -4.3, 6.247], [49, 18.75, 0, -4.3, 3.185], [49, 16.125, 0, -2.784, 3.562], [49, 16.125, 0, -5.815, 1.011], [4, 19.6, 0, -4.3, 5.111], [1, 17.804, 0, -1.827, 5.413], [4, 14.897, 0, -2.772, 4.624], [1, 14.896, 0, -5.828, 4.137], [4, 17.803, 0, -6.773, 6.222], [86, -22, 0, 7.5, 3.828], [49, -20.25, 0, 7.5, 4.627], [49, -22.875, 0, 9.016, 6.003], [49, -22.875, 0, 5.985, 3.074], [1, -19.4, 0, 7.5, 4.999], [8, -21.196, 0, 9.973, 5.365], [1, -24.103, 0, 9.028, 1.193], [8, -24.104, 0, 5.972, 3.486], [1, -21.197, 0, 5.027, 3.001], [89, -16.6, 0, 6.4, 3.303], [0, -16.937, 0.84, 6.281, 2.757, 122], [11, -16.329, 0.84, 6.168, 2.999, 122], [1, -16.534, 0.84, 6.751, 1.073, 122], [49, -14.85, 0, 6.4, 0.02], [49, -17.475, 0, 7.916, 1.088], [49, -17.475, 0, 4.885, 0.151], [0, -14, 0, 6.4, 6.175], [11, -15.796, 0, 8.873, 0.378], [0, -18.703, 0, 7.928, 1.096], [11, -18.704, 0, 4.872, 2.545], [0, -15.797, 0, 3.927, 3.135], [87, -19, 0, 11.7, 4.601], [49, -17.25, 0, 11.7, 2.314], [49, -19.875, 0, 13.216, 2.262], [49, -19.875, 0, 10.185, 4.973], [9, -16.4, 0, 11.7, 3.33], [10, -18.196, 0, 14.173, 5.016], [9, -21.103, 0, 13.228, 2.59], [10, -21.104, 0, 10.172, 3.535], [9, -18.197, 0, 9.227, 1.839], [86, 14, 0, 7.5, 3.313], [49, 15.75, 0, 7.5, 4.879], [49, 13.125, 0, 9.016, 0.503], [49, 13.125, 0, 5.985, 1.585], [11, 16.6, 0, 7.5, 4.867], [11, 14.804, 0, 9.973, 2.701], [11, 11.897, 0, 9.028, 2.242], [11, 11.896, 0, 5.972, 5.782], [11, 14.803, 0, 5.027, 1.579], [89, 19.4, 0, 6.4, 2.271], [7, 19.329, 0.84, 6.05, 2.537, 152], [11, 19.738, 0.84, 6.513, 6.12, 152], [11, 19.133, 0.84, 6.636, 3.462, 152], [49, 21.15, 0, 6.4, 2.741], [49, 18.525, 0, 7.916, 2.127], [49, 18.525, 0, 4.885, 3.374], [2, 22, 0, 6.4, 3.596], [11, 20.204, 0, 8.873, 6.195], [2, 17.297, 0, 7.928, 5.284], [11, 17.296, 0, 4.872, 3.114], [2, 20.203, 0, 3.927, 2.744], [87, 17, 0, 11.7, 4.383], [49, 18.75, 0, 11.7, 5.85], [49, 16.125, 0, 13.216, 3.46], [49, 16.125, 0, 10.185, 4.13], [0, 19.6, 0, 11.7, 2.455], [9, 17.804, 0, 14.173, 3.831], [0, 14.897, 0, 13.228, 5.378], [9, 14.896, 0, 10.172, 2.412], [0, 17.803, 0, 9.227, 1.856], [107, -20, 0, -23, 0], [59, -22.6, 0, -21.8, 0.2], [0, -20.4, 0, -20.1, 0.569], [0, -20.769, 0, -19.762, 4.294], [0, -20.338, 0, -20.804, 4.6], [0, -19.873, 0, -19.413, 6.061], [0, -21.385, 0, -20.274, 1.994], [0, -19.457, 0, -20.7, 1.631], [0, -20.718, 0, -18.917, 0.424], [0, -21.009, 0, -21.274, 4.526], [0, -19.072, 0, -19.614, 5.819], [36, -17.7, 0, -22, 4.927], [107, -20, 0, 23, 3.142], [59, -22.6, 0, 21.8, 0.2], [2, -20.4, 0, 20.1, 5.207], [2, -20.677, 0, 20.353, 6.049], [2, -20.354, 0, 19.572, 1.423], [2, -20.005, 0, 20.616, 6.15], [2, -21.139, 0, 19.969, 1.776], [2, -19.692, 0, 19.65, 3.383], [2, -20.639, 0, 20.987, 2.457], [2, -20.857, 0, 19.219, 4.483], [2, -19.404, 0, 20.464, 4.776], [2, -21.44, 0, 20.529, 3.919], [2, -19.897, 0, 19.026, 4.558], [2, -20.028, 0, 21.287, 3.905], [2, -21.524, 0, 19.448, 3.733], [2, -19.079, 0, 19.81, 1.708], [2, -21.208, 0, 21.247, 5.227], [2, -20.586, 0, 18.66, 3.032], [36, -17.7, 0, 22, 0.879], [106, -10, 0, -23, 0], [59, -12.6, 0, -21.8, 0.2], [3, -10.4, 0, -20.1, 4.54], [3, -10.677, 0, -19.847, 2.915], [3, -10.354, 0, -20.628, 3.516], [3, -10.005, 0, -19.584, 3.464], [3, -11.139, 0, -20.231, 5.579], [3, -9.692, 0, -20.55, 5.988], [3, -10.639, 0, -19.213, 0.963], [3, -10.857, 0, -20.981, 0.639], [3, -9.404, 0, -19.736, 1.803], [3, -11.44, 0, -19.671, 3.291], [3, -9.897, 0, -21.174, 2.468], [3, -10.028, 0, -18.913, 5.718], [3, -11.524, 0, -20.752, 5.386], [3, -9.079, 0, -20.39, 3.331], [3, -11.208, 0, -18.953, 5.705], [3, -10.586, 0, -21.54, 1.751], [36, -7.7, 0, -22, 3.098], [106, -10, 0, 23, 3.142], [59, -12.6, 0, 21.8, 0.2], [24, -10.4, 0, 20.1, 5.818], [24, -10.769, 0, 20.438, 4.247], [24, -10.338, 0, 19.396, 5], [24, -9.873, 0, 20.787, 2.096], [24, -11.385, 0, 19.926, 5.715], [24, -9.457, 0, 19.5, 6.092], [24, -10.718, 0, 21.283, 5.295], [24, -11.009, 0, 18.926, 0.017], [24, -9.072, 0, 20.586, 1.052], [36, -7.7, 0, 22, 4.729], [107, 0, 0, -23, 0], [59, -2.6, 0, -21.8, 0.2], [17, -0.4, 0, -20.1, 0.657], [17, -0.769, 0, -19.762, 0.518], [17, -0.338, 0, -20.804, 5.729], [17, 0.127, 0, -19.413, 1.704], [17, -1.385, 0, -20.274, 3.703], [17, 0.543, 0, -20.7, 1.647], [17, -0.718, 0, -18.917, 4.988], [17, -1.009, 0, -21.274, 4.521], [17, 0.928, 0, -19.614, 0.361], [36, 2.3, 0, -22, 2.806], [107, 0, 0, 23, 3.142], [59, -2.6, 0, 21.8, 0.2], [22, -0.4, 0, 20.1, 6.154], [22, -0.769, 0, 20.438, 0.518], [22, -0.338, 0, 19.396, 0.537], [22, 0.127, 0, 20.787, 2.395], [22, -1.385, 0, 19.926, 4.959], [22, 0.543, 0, 19.5, 4.344], [22, -0.718, 0, 21.283, 1.709], [22, -1.009, 0, 18.926, 3.126], [22, 0.928, 0, 20.586, 0.668], [36, 2.3, 0, 22, 3.033], [106, 10, 0, -23, 0], [59, 7.4, 0, -21.8, 0.2], [23, 9.6, 0, -20.1, 2.747], [23, 9.231, 0, -19.762, 3.42], [23, 9.662, 0, -20.804, 1.056], [23, 10.127, 0, -19.413, 4.852], [23, 8.615, 0, -20.274, 1.905], [23, 10.543, 0, -20.7, 4.347], [23, 9.282, 0, -18.917, 5.23], [23, 8.991, 0, -21.274, 0.232], [23, 10.928, 0, -19.614, 1.144], [36, 12.3, 0, -22, 4.506], [106, 10, 0, 23, 3.142], [59, 7.4, 0, 21.8, 0.2], [1, 9.6, 0, 20.1, 5.61], [1, 9.323, 0, 20.353, 1.771], [1, 9.646, 0, 19.572, 5.277], [1, 9.995, 0, 20.616, 4.048], [1, 8.861, 0, 19.969, 2.026], [1, 10.308, 0, 19.65, 0.595], [1, 9.361, 0, 20.987, 0.671], [1, 9.143, 0, 19.219, 6.21], [1, 10.596, 0, 20.464, 4.357], [1, 8.56, 0, 20.529, 1.62], [1, 10.103, 0, 19.026, 3.254], [1, 9.972, 0, 21.287, 0.445], [1, 8.476, 0, 19.448, 3.242], [1, 10.921, 0, 19.81, 2.68], [1, 8.792, 0, 21.247, 4.896], [1, 9.414, 0, 18.66, 1.02], [36, 12.3, 0, 22, 4.657], [107, 20, 0, -23, 0], [59, 17.4, 0, -21.8, 0.2], [16, 19.6, 0, -20.1, 1.071], [16, 19.323, 0, -19.847, 1.501], [16, 19.646, 0, -20.628, 1.286], [16, 19.995, 0, -19.584, 5.532], [16, 18.861, 0, -20.231, 0.194], [16, 20.308, 0, -20.55, 0.21], [16, 19.361, 0, -19.213, 5.908], [16, 19.143, 0, -20.981, 5.787], [16, 20.596, 0, -19.736, 3.039], [16, 18.56, 0, -19.671, 3.617], [16, 20.103, 0, -21.174, 4.43], [16, 19.972, 0, -18.913, 1.072], [16, 18.476, 0, -20.752, 3.255], [16, 20.921, 0, -20.39, 0.468], [16, 18.792, 0, -18.953, 3.74], [16, 19.414, 0, -21.54, 4.533], [36, 22.3, 0, -22, 5.31], [107, 20, 0, 23, 3.142], [59, 17.4, 0, 21.8, 0.2], [12, 19.6, 0, 20.1, 0.438], [12, 19.323, 0, 20.353, 3.582], [12, 19.646, 0, 19.572, 2.327], [12, 19.995, 0, 20.616, 0.351], [12, 18.861, 0, 19.969, 5.783], [12, 20.308, 0, 19.65, 1.714], [12, 19.361, 0, 20.987, 0.975], [12, 19.143, 0, 19.219, 1.781], [12, 20.596, 0, 20.464, 2.184], [12, 18.56, 0, 20.529, 4.984], [12, 20.103, 0, 19.026, 5.175], [12, 19.972, 0, 21.287, 5.441], [12, 18.476, 0, 19.448, 4.86], [12, 20.921, 0, 19.81, 4.446], [12, 18.792, 0, 21.247, 5.433], [12, 19.414, 0, 18.66, 4.006], [36, 22.3, 0, 22, 4.411], [66, -27, 0, -15, 4.323], [80, -27, 0, -12.8, 1.571], [51, -27, 0, -16.7, 1.939], [66, 27, 0, -15, 2.534], [80, 27, 0, -12.8, -1.571], [51, 27, 0, -16.7, 4.146], [66, -27, 0, 16, 2.057], [80, -27, 0, 18.2, 1.571], [51, -27, 0, 14.3, 1.519], [66, 27, 0, 16, 3.12], [80, 27, 0, 18.2, -1.571], [51, 27, 0, 14.3, 3.759], [116, 29.5, 0, 0, 4.242], [114, 20.86, 0, 20.859, 2.68], [116, 1e-3, 0, 29.5, 4.468], [114, -20.858, 0, 20.861, 1.518], [116, -29.5, 0, 3e-3, 4.636], [114, -20.862, 0, -20.857, 3.264], [116, -4e-3, 0, -29.5, 2.765], [114, 20.856, 0, -20.863, 2.461], [102, -9, 0, -12, 5.124], [103, 9, 0, -12, 0.783], [102, 9, 0, 13, 3.48], [103, -9, 0, 13, 3.394], [63, 13.4, 0, 0, 4.144], [63, 12.38, 0, 5.128, 3.94], [63, 9.475, 0, 9.475, 0.488], [63, 5.128, 0, 12.38, 2.631], [63, 1e-3, 0, 13.4, 5.939], [63, -5.127, 0, 12.38, 4.476], [63, -9.475, 0, 9.476, 3.216], [63, -12.38, 0, 5.129, 4.368], [63, -13.4, 0, 1e-3, 1.988], [63, -12.381, 0, -5.127, 6.13], [63, -9.476, 0, -9.474, 0.396], [63, -5.13, 0, -12.379, 4.792], [63, -2e-3, 0, -13.4, 2.806], [63, 5.126, 0, -12.381, 1.411], [63, 9.474, 0, -9.477, 3.093], [63, 12.379, 0, -5.13, 1.416], [11, 19.986, 0, 1.245, 3.026], [11, 20.832, 0, 0.936, 1.093], [11, 21.64, 0, 0.539, 0.269], [11, 22.4, 0, 0.058, 4.407], [11, 23.106, 0, -0.501, 4.791], [11, 23.747, 0, -1.132, 1.357], [11, 24.318, 0, -1.828, 0.041], [11, 24.812, 0, -2.58, 3.028], [11, 25.222, 0, -3.381, 4.178], [11, 25.545, 0, -4.221, 1.96], [11, 25.777, 0, -5.091, 3.368], [11, 25.914, 0, -5.981, 5.908], [2, 0.249, 0, 7.025, 3.987], [2, -0.196, 0, 8.766, 0.748], [2, -0.25, 0, 9.664, 3.436], [2, -0.19, 0, 10.562, 2.849], [2, -0.017, 0, 11.445, 4.222], [2, 0.266, 0, 12.3, 5.145], [2, 1.144, 0, 13.867, 3.613], [2, 1.724, 0, 14.555, 4.882], [2, 2.386, 0, 15.165, 3.311], [2, 3.12, 0, 15.685, 4.729], [8, 2.651, 0, 2.775, 4.537], [8, 1.709, 0, -2.486, 5.399], [8, 1.815, 0, -3.38, 4.239], [8, 1.996, 0, -4.261, 3.938], [8, 2.251, 0, -5.124, 0.944], [8, 2.578, 0, -5.963, 1.602], [13, -15.051, 0, 14.614, 3.259], [13, -14.176, 0, 14.825, 5.182], [13, -13.321, 0, 15.105, 1.705], [13, -12.49, 0, 15.451, 1.15], [13, -11.689, 0, 15.862, 2.056], [13, -10.924, 0, 16.335, 4.401], [13, -10.198, 0, 16.867, 4.058], [13, -9.516, 0, 17.455, 2.062], [13, -8.883, 0, 18.094, 0.678], [13, -8.302, 0, 18.782, 1.956], [13, -7.778, 0, 19.513, 5.896], [13, -7.313, 0, 20.284, 0.594], [0, -12.859, 0, 8.382, 0.027], [0, -11.959, 0, 8.385, 6.134], [0, -11.061, 0, 8.45, 3.191], [0, -10.17, 0, 8.576, 6.104], [0, -9.29, 0, 8.763, 3.826], [0, -8.424, 0, 9.009, 2.426], [0, -7.577, 0, 9.315, 4.839], [0, -6.754, 0, 9.677, 1.727], [0, -5.957, 0, 10.095, 2.307], [0, -5.19, 0, 10.567, 4.157], [0, -4.458, 0, 11.091, 4.807], [0, -3.763, 0, 11.663, 3.39], [10, -7.275, 0, 4.111, 2.505], [10, -7.253, 0, 5.011, 1.414], [10, -7.106, 0, 5.898, 4.79], [10, -6.836, 0, 6.757, 1.024], [10, -6.45, 0, 7.57, 2.036], [10, -5.954, 0, 8.321, 0.613], [10, -5.358, 0, 8.996, 2.104], [10, -4.674, 0, 9.581, 5.871], [10, -3.916, 0, 10.065, 5.58], [10, -3.097, 0, 10.44, 3.668], [10, -2.235, 0, 10.696, 4.585], [10, -1.345, 0, 10.83, 5.419], [21, -15.346, 0, -10.538, 0.959], [21, -17.632, 0, -9.103, 2.867], [21, -18.382, 0, -8.606, 2.322], [21, -19.126, 0, -8.099, 0.057], [21, -19.864, 0, -7.584, 0.039], [21, -20.595, 0, -7.059, 3.986], [21, -21.319, 0, -6.525, 2.675], [21, -22.037, 0, -5.982, 1.892], [21, -22.748, 0, -5.43, 0.27], [21, -23.452, 0, -4.869, 2.756], [10, 14.07, 0, 1.496, 6.042], [10, 13.894, 0, 0.613, 2.095], [10, 13.957, 0, -1.18, 5.437], [10, 14.196, 0, -2.048, 5.131], [10, 14.566, 0, -2.868, 5.016], [10, 15.059, 0, -3.621, 5.884], [10, 15.662, 0, -4.289, 4.366], [10, 17.98, 0, -5.631, 4.435], [10, 18.859, 0, -5.822, 2.016], [169, 15.361, 0, -8.283, 4.788, -1, [1, -28, 28, -28, 28, 0.185, 3.454, 1.447]], [168, -2.148, 0, 8.476, 5.686, -1, [1, -28, 28, -28, 28, 0.9, 0.084, 1.445]], [170, -23.719, 0, -23.391, 2.527, -1, [1, -28, 28, -28, 28, 0.549, 4.064, 1.54]], [174, 14.133, 0, 14.611, 3.163, -1, [1, -28, 28, -28, 28, 2.788, 5.463, 1.417]], [177, 22.046, 0, -8.391, 5.716, -1, [1, -28, 28, -28, 28, 2.386, 2.97, 1.34]], [169, -0.167, 0, 23.841, 4.607, -1, [1, -28, 28, -28, 28, 1.034, 4.566, 1.55]], [173, 11.506, 0, 6.26, 5.158, -1, [1, -28, 28, -28, 28, 0.252, 4.743, 1.651]], [168, -4.913, 0, 12.432, 4.884, -1, [1, -28, 28, -28, 28, 1.533, 2.551, 1.666]], [177, -18.167, 0, 8.21, 1.476, -1, [1, -28, 28, -28, 28, 1.71, 2.821, 1.427]], [170, 9.254, 0, 5.568, 5.269, -1, [1, -28, 28, -28, 28, 0.297, 1.16, 1.616]], [166, 16.439, 0, -9.483, 4.033, -1, [1, -28, 28, -28, 28, 1.038, 4.86, 1.233]], [168, -1.688, 0, 5.597, 0.642, -1, [1, -28, 28, -28, 28, 2.914, 0.382, 1.475]], [172, -17.023, 0, 15.78, 5.839, -1, [1, -28, 28, -28, 28, 2.017, 0.194, 1.211]], [172, -14.287, 0, -10.141, 2.732, -1, [1, -28, 28, -28, 28, 0.508, 0.625, 1.387]], [173, 23.256, 0, 8.01, 4.148, -1, [1, -28, 28, -28, 28, 1.409, 2.117, 1.152]], [169, 3.74, 0, 6.228, 5.623, -1, [1, -28, 28, -28, 28, 0.223, 1.535, 1.143]], [170, 10.946, 0, 22.534, 0.517, -1, [1, -28, 28, -28, 28, 2.309, 5.722, 1.37]], [177, 17.501, 0, -1.887, 0.333, -1, [1, -28, 28, -28, 28, 0.727, 4.855, 1.187]], [169, 15.163, 0, 9.24, 2.58, -1, [1, -28, 28, -28, 28, 1.527, 4.68, 1.519]], [173, -10.996, 0, -16.349, 5.96, -1, [1, -28, 28, -28, 28, 2.482, 2.22, 1.397]], [40, 16.011, 0, -19.323, 0.347, -1, [2, -28, 28, -28, 28, 0.786, 5.327, 0.914]], [40, 13.861, 0, -2.144, 2.06, -1, [2, -28, 28, -28, 28, 1.119, 0.554, 0.737]], [39, -18.538, 0, -7.96, 3.341, -1, [2, -28, 28, -28, 28, 0.78, 3.802, 0.973]], [40, -20.373, 0, 20.443, 5.252, -1, [2, -28, 28, -28, 28, 2.126, 5.249, 0.725]], [40, 20.027, 0, 15.838, 2.136, -1, [2, -28, 28, -28, 28, 0.404, 2.443, 0.53]], [34, 15.148, 0, -22.502, 1.355], [35, -14.042, 0, 23.463, 4.446], [35, 26.003, 0, -9.696, 1.587], [29, 0.069, 0, 24.516, 5.105], [34, 19.912, 0, 24.477, 5.011], [34, -1.992, 0, -15.005, 3.207], [34, -18.432, 0, 18.037, 0.852], [34, 3.128, 0, 20.888, 2.783], [46, 23.013, 0, -8.332, 0.027], [34, -2.005, 0, 24.539, 5.441], [35, 0.675, 0, 11.341, 4.82], [34, -19.347, 0, -0.54, 3.527], [34, -13.481, 0, 26.32, 3.625], [46, 20.591, 0, 9.449, 2.667], [46, -2.167, 0, 14.478, 2.509], [34, 17.596, 0, -19.113, 0.804], [117, 4, 6.387, -62, 0], [114, 24.63, 0, -61, 0.116], [117, 24.748, 0, -56.386, 0.7], [117, 21.032, 4e-3, -52.8, 1.677], [117, 17.638, 0, -47.654, 1.734], [116, 12.892, 0.053, -45.935, 5.762], [115, 6.976, 0.016, -43.108, 4.157], [115, 0.784, 0.021, -42.693, 4.771], [114, -5.03, 0.032, -44.944, 5], [116, -10.327, 4e-3, -48.534, 5.139], [115, -15.064, 0, -51.119, 3.725], [115, -16.633, 0, -56.48, 2.601], [117, -18.829, 0.164, -60.998, 4.7], [116, -16.257, 1.53, -65.858, 1.111], [117, -14.542, 2.276, -69.862, 4.555], [116, -9.473, 0.723, -74.542, 6.101], [117, -4.967, 0.265, -76.014, 4.685], [115, 0.984, 0.242, -78.504, 1.242], [116, 6.996, 0.453, -77.599, 1.244], [115, 13.044, 0.12, -77.218, 0.557], [116, 18.609, 5e-3, -75.185, 3.568], [116, 21.178, 3e-3, -70.736, 5.265], [115, 24.282, 0, -66.349, 3.692], [41, -28, 0, -50, 2.009], [42, -28, 0, -48.95, 3.108], [43, -28, 0, -47.9, 4.026], [41, -28, 0, -46.85, 3.453], [42, -28, 0, -45.8, 5.576], [42, -26.95, 0, -50, 0.818], [43, -26.95, 0, -48.95, 0.811], [41, -26.95, 0, -47.9, 2.234], [42, -26.95, 0, -46.85, 0.806], [43, -26.95, 0, -45.8, 0.464], [43, -25.9, 0, -50, 2.443], [41, -25.9, 0, -48.95, 0.015], [42, -25.9, 0, -47.9, 3.697], [43, -25.9, 0, -46.85, 5.937], [41, -25.9, 0, -45.8, 3.828], [41, -24.85, 0, -50, 6.181], [42, -24.85, 0, -48.95, 0.329], [43, -24.85, 0, -47.9, 4.119], [41, -24.85, 0, -46.85, 1.798], [42, -24.85, 0, -45.8, 5.57], [42, -23.8, 0, -50, 4.614], [43, -23.8, 0, -48.95, 0.331], [41, -23.8, 0, -47.9, 1.038], [42, -23.8, 0, -46.85, 6.229], [43, -23.8, 0, -45.8, 4.767], [43, -22.75, 0, -50, 4.565], [41, -22.75, 0, -48.95, 4.999], [42, -22.75, 0, -47.9, 2.691], [43, -22.75, 0, -46.85, 5.807], [41, -22.75, 0, -45.8, 4.119], [41, -21.7, 0, -50, 2.704], [42, -21.7, 0, -48.95, 3.748], [43, -21.7, 0, -47.9, 4.65], [41, -21.7, 0, -46.85, 4.037], [43, 22, 0, -80, 5.95], [42, 22, 0, -78.95, 5.485], [41, 22, 0, -77.9, 5.728], [43, 22, 0, -76.85, 1.758], [42, 22, 0, -75.8, 4.323], [43, 23.05, 0, -80, 5.733], [42, 23.05, 0, -78.95, 2.816], [41, 23.05, 0, -77.9, 2.923], [43, 23.05, 0, -76.85, 2.705], [42, 23.05, 0, -75.8, 3.05], [43, 24.1, 0, -80, 3.79], [42, 24.1, 0, -78.95, 2.205], [41, 24.1, 0, -77.9, 3.241], [43, 24.1, 0, -76.85, 5.839], [42, 24.1, 0, -75.8, 1.015], [43, 25.15, 0, -80, 3.555], [42, 25.15, 0, -78.95, 0.463], [41, 25.15, 0, -77.9, 2.32], [43, 25.15, 0, -76.85, 3.362], [42, 25.15, 0, -75.8, 3.455], [43, 26.2, 0, -80, 6.134], [42, 26.2, 0, -78.95, 4.857], [41, 26.2, 0, -77.9, 4.828], [43, 26.2, 0, -76.85, 4.346], [42, 26.2, 0, -75.8, 2.841], [43, 27.25, 0, -80, 4.881], [42, 27.25, 0, -78.95, 5.571], [41, 27.25, 0, -77.9, 2.994], [43, 27.25, 0, -76.85, 1.007], [42, 27.25, 0, -75.8, 1.739], [11, -18, 3e-3, -58, 3.536], [11, -18.301, 1e-3, -57.724, 4.817], [11, -17.949, 5e-3, -58.575, 5.992], [11, -17.57, 3e-3, -57.439, 2.947], [11, -18.804, 2e-3, -58.142, 2.028], [11, -17.23, 0.012, -58.49, 2.765], [8, -16.3, 9e-3, -58, 3.015], [19, -16.798, 0, -56.798, 3.916], [21, -18, 0, -56.3, 1.075], [20, -19.202, 0, -56.798, 1.873], [8, -19.7, 1e-3, -58, 3.539], [19, -19.202, 3e-3, -59.202, 0.538], [21, -18, 6e-3, -59.7, 3.443], [20, -16.798, 0.017, -59.202, 3.435], [46, -15.7, 9e-3, -58, 0.852], [33, -20.2, 1e-3, -57.6, 1.111], [31, -18, 0, -55.7, 3.799], [26, -16.6, 0.058, -60, 4.647], [1, 20, 0, -50, 2.635], [1, 19.699, 0, -49.724, 4.497], [1, 20.051, 0, -50.575, 0.62], [1, 20.43, 0, -49.439, 2.354], [1, 19.196, 0, -50.142, 1.687], [1, 20.77, 0, -50.49, 4.36], [11, 21.7, 0, -50, 3.225], [19, 21.202, 0, -48.798, 1.149], [7, 20, 0, -48.3, 3.414], [20, 18.798, 0, -48.798, 5.029], [11, 18.3, 0.023, -50, 1.965], [19, 18.798, 0.054, -51.202, 6.016], [7, 20, 0.023, -51.7, 3.622], [20, 21.202, 0, -51.202, 1.662], [46, 22.3, 0, -50, 3.458], [33, 17.8, 0.033, -49.6, 5.608], [31, 20, 0, -47.7, 5.792], [26, 21.4, 0, -52, 6.273], [10, -6, 0.021, -45, 0.646], [10, -6.301, 0.014, -44.724, 2.424], [10, -5.949, 0.036, -45.575, 4.657], [10, -5.57, 6e-3, -44.439, 4.994], [10, -6.804, 0.024, -45.142, 1.323], [10, -5.23, 0.033, -45.49, 0.291], [10, -4.3, 0.08, -45, 1.067], [19, -4.798, 0, -43.798, 3.29], [2, -6, 0, -43.3, 0.823], [20, -7.202, 0, -43.798, 5.367], [10, -7.7, 3e-3, -45, 1.956], [19, -7.202, 0.015, -46.202, 3.708], [2, -6, 0.047, -46.7, 5.042], [20, -4.798, 0.081, -46.202, 4.303], [46, -3.7, 0.08, -45, 4.604], [33, -8.2, 0, -44.6, 1.431], [31, -6, 0, -42.7, 2.596], [26, -4.6, 0.166, -47, 5.177], [11, 24, 0, -68, 1.901], [11, 23.699, 0, -67.724, 2.183], [11, 24.051, 0, -68.575, 4.124], [11, 24.43, 0, -67.439, 0.357], [11, 23.196, 6e-3, -68.142, 3.649], [11, 24.77, 0, -68.49, 5.752], [2, 25.7, 0, -68, 1.542], [19, 25.202, 0, -66.798, 4.762], [8, 24, 0, -66.3, 1.652], [20, 22.798, 0.038, -66.798, 1.168], [2, 22.3, 0.031, -68, 0.998], [19, 22.798, 0.017, -69.202, 2.005], [8, 24, 0, -69.7, 4.317], [20, 25.202, 0, -69.202, 3.301], [46, 26.3, 0, -68, 3.281], [33, 21.8, 0.045, -67.6, 1.36], [31, 24, 0, -65.7, 4.692], [26, 25.4, 0, -70, 5.077], [4, -24, 0, -78, 1.267], [4, -24.301, 0, -77.724, 2.105], [4, -23.949, 0, -78.575, 3.318], [4, -23.57, 8e-3, -77.439, 4.483], [4, -24.804, 0, -78.142, 0.753], [4, -23.23, 0, -78.49, 3.514], [13, -22.3, 0.026, -78, 3.68], [19, -22.798, 0.037, -76.798, 5.87], [7, -24, 0.021, -76.3, 3.798], [20, -25.202, 0, -76.798, 5.608], [13, -25.7, 0, -78, 4.806], [19, -25.202, 0, -79.202, 0.653], [7, -24, 0, -79.7, 0.13], [20, -22.798, 0, -79.202, 5.786], [46, -21.7, 0.04, -78, 4.13], [33, -26.2, 0, -77.6, 1.834], [31, -24, 0.033, -75.7, 6.16], [26, -22.6, 0, -80, 0.901], [109, -26, 0, -64, 6.066], [90, -12, 0.217, -79, 5.745], [110, -22, 0, -44.5, 0.3], [37, -16, 0, -41.8, 5.99], [37, -14.5, 0, -41.379, 0.929], [37, -13, 0, -41.345, 0.569], [37, -11.5, 0, -41.729, 2.734], [37, -10, 0, -42.178, 4.722], [37, -8.5, 0, -42.279, 3.281], [37, -7, 0, -41.94, 3.493], [37, -5.5, 0, -41.472, 3.041], [37, -4, 0, -41.305, 3.299], [37, -2.5, 0, -41.594, 4.074], [76, 18, 1.046, -62, -1.571], [76, 11, 1.025, -49.876, -2.618], [76, -2.999, 1.072, -49.875, -3.665], [76, -10, 1.21, -61.999, -4.712], [76, -3.001, 1.063, -74.123, -5.759], [76, 10.998, 1.11, -74.125, -6.807], [78, -4, 1e-3, -80.5, 0], [78, -2.9, 1e-3, -80.5, 0], [78, -1.8, 5e-3, -80.5, 0], [78, -0.7, 5e-3, -80.5, 0], [78, 0.4, 0.011, -80.5, 0], [78, 1.5, 0.014, -80.5, 0], [173, 12.707, 1.809, -53.394, 3.375, -1, [1, -29, 29, -81, -42, 1.23, 1.831, 1.688]], [172, -19.949, 0, -49.317, 6.172, -1, [1, -29, 29, -81, -42, 0.82, 2.254, 1.147]], [172, -2.09, 1.831, -72.576, 4.011, -1, [1, -29, 29, -81, -42, 1.223, 5.898, 1.373]], [173, 22.266, 0, -76.989, 3.216, -1, [1, -29, 29, -81, -42, 0.909, 0.304, 1.641]], [166, 10.771, 1.385, -73.458, 3.895, -1, [1, -29, 29, -81, -42, 0.174, 5.674, 1.34]], [168, -9.826, 1.004, -58.854, 1.502, -1, [1, -29, 29, -81, -42, 0.596, 0.132, 1.173]], [174, 19.064, 0.416, -67.951, 5.469, -1, [1, -29, 29, -81, -42, 2.628, 4.374, 1.24]], [173, -25.314, 0, -76.766, 3.314, -1, [1, -29, 29, -81, -42, 0.808, 1.248, 1.275]], [174, -14.289, 2e-3, -52.44, 1.22, -1, [1, -29, 29, -81, -42, 1.808, 1.947, 1.537]], [39, 18.018, 0.158, -72.238, 2.707, -1, [2, -29, 29, -81, -42, 1.321, 1.186, 0.936]], [39, 12.806, 3.503, -60.377, 0.176, -1, [2, -29, 29, -81, -42, 2.904, 4.521, 0.652]], [39, 15.148, 1.53, -68.507, 1.799, -1, [2, -29, 29, -81, -42, 0.543, 2.894, 0.958]], [70, -14.9, 0.083, -59.889, 3.873, -1, [2, -29, 29, -81, -42, 1.353, 2.13, 0.66]], [70, 4.287, 0.73, -47.119, 4.498, -1, [2, -29, 29, -81, -42, 1.568, 3.677, 0.564]], [39, 15.556, 0, -45.366, 4.972, -1, [2, -29, 29, -81, -42, 2.244, 3.52, 0.581]], [70, 6.406, 6.161, -62.471, 4.698, -1, [2, -29, 29, -81, -42, 0.458, 1.118, 0.667]], [101, 6.127, 3.319, -53.005, 4.191], [100, -1.005, 5.275, -63.287, 0.1], [101, -20.565, 3e-3, -80.461, 0.909], [99, -17.5, 0.698, -76.474, 3.236], [99, 2.165, 3.507, -70.772, 1.781], [99, -28.441, 0, -65.351, 2.642], [100, 22.676, 0, -44.761, 3.281], [99, -6.088, 0.58, -50.146, 1.339], [100, 6.566, 4.941, -56.6, 1.354], [101, 19.25, 0.482, -58.125, 1.737], [101, -23.688, 0.064, -74.808, 0.782], [101, -22.662, 0.157, -63.597, 0.303], [100, -3.292, 4.225, -63.757, 4.773], [101, -6.523, 2.706, -62.116, 1.663], [100, -4.818, 1.639, -52.875, 4.081], [99, -27.793, 0, -70.938, 4.528], [11, -2.563, 2.398, -53.05, 4.393], [2, 4.516, 3.438, -52.951, 1.319], [6, -21.478, 0.012, -60.117, 5.869], [19, -19.999, 0, -55.689, 1.957], [19, 7.86, 5.699, -63.493, 4.042], [0, -4.149, 3.185, -66.97, 1.184], [13, -18.979, 4e-3, -80.413, 5.956], [20, -18.861, 0, -52.252, 4.692], [1, -13.36, 0.149, -59.651, 1.949], [10, 25.824, 0, -79.228, 2.713], [8, -12.856, 0.019, -52.163, 0.763], [11, 26.336, 0, -80.6, 0.79], [13, -7.319, 1.7, -69.612, 4.942], [11, -15.384, 0, -47.353, 1.072], [8, -15.62, 2.05, -72.561, 4.699], [7, 25.293, 0, -45.668, 5.702], [1, 4.716, 0.591, -46.734, 0.582], [13, -12.144, 0.936, -75.554, 3.61], [8, -5.42, 2.061, -54.959, 6.173], [11, -24.379, 0, -52.825, 2.927], [8, 27.309, 0, -69.693, 5.57], [13, 12.652, 0, -42.256, 1.988], [0, 11.078, 1.312, -50.704, 2.216], [5, -17.71, 0.119, -79.458, 0.312], [2, 12.736, 2.635, -68.056, 3.705], [0, -21.656, 0, -51.892, 2.897], [5, -19.52, 0, -44.919, 5.281], [0, 15.419, 0.519, -51.442, 0.035], [10, 14.578, 2.56, -64.049, 0.174], [4, -12.722, 1.842, -72.511, 3.298], [9, 2.839, 5.575, -57.623, 1.973], [11, 4.526, 0.544, -46.509, 1.64], [19, 23.372, 0, -74.608, 3.805], [21, 22.889, 0.032, -66.136, 4e-3], [8, 14.283, 2.331, -57.535, 5.545], [2, -21.954, 0.664, -68.19, 4.501], [13, -20.879, 0.97, -68.497, 2.62], [13, 2.03, 5.64, -58.259, 2.236], [13, 23.539, 0, -50.603, 1.614], [21, 29.652, 0, -63.799, 0.587], [5, 22.031, 0, -72.852, 2.052], [11, -29.938, 0, -43.917, 0.5], [4, -22.02, 0.053, -61.839, 0.333], [6, -24.58, 0.016, -75.964, 0.996], [8, 7.065, 5.855, -60.082, 6.207], [4, -27.018, 0, -48.584, 0.514], [12, 8.734, 4.737, -57.606, 6.105], [12, 15.93, 0.112, -75.043, 0.166], [12, 13.143, 2.719, -56.89, 2.778], [12, 12.935, 0, -42.369, 1.864], [12, 17.383, 0.784, -55.968, 3.756], [12, -13.504, 1.503, -65.544, 2.656], [12, 1.425, 5.766, -64.999, 7e-3], [12, -20.69, 0.797, -66.562, 3.522], [12, 13.324, 1.28, -71.776, 4.283], [12, -14.959, 0.479, -62.056, 5.619], [12, -14.595, 1.419, -74.62, 0.284], [12, 20.887, 0, -42.941, 1.12], [12, 22.631, 0, -74.572, 4.078], [12, 13.414, 1.82, -54.161, 2.98], [12, -6.414, 0.911, -52.033, 3.328], [12, -15.785, 0, -52.233, 3.306], [12, 13.705, 1.977, -55.202, 3.236], [12, 2.407, 1.127, -75.758, 3.121], [12, 11.038, 3.281, -55.889, 1.36], [12, -5.495, 0.291, -48.188, 4.037], [12, 15.466, 0.213, -74.602, 5.041], [12, 22.905, 0.031, -67.105, 0.703], [4, -17.113, 0, -46.017, 1.121], [4, -17.931, 0, -45.641, 2.236], [4, -18.787, 0, -45.366, 1.974], [4, -19.671, 0, -45.196, 2.187], [4, -20.569, 0, -45.132, 0.796], [4, -23.217, 0, -45.585, 3.369], [4, -24.82, 0, -46.398, 3.82], [4, -13.02, 0.496, -61.664, 2.489], [4, -13.919, 0.446, -61.645, 4.511], [4, -14.815, 0.425, -61.735, 1.656], [4, -15.693, 0.427, -61.931, 4.95], [4, -19.405, 0.699, -64.36, 4.448], [4, -19.936, 0.709, -65.086, 2.593], [4, -8.517, 0, -46.747, 5.328], [4, -7.655, 4e-3, -46.487, 0.965], [4, -6.831, 0.025, -46.126, 3.554], [4, -4.132, 0, -43.792, 2.521], [4, -3.656, 0, -43.029, 0.459], [4, -5.407, 3.115, -59.47, 4.951], [4, -6.201, 2.658, -59.046, 3.819], [4, -7.04, 2.186, -58.72, 1.857], [4, -7.912, 1.725, -58.497, 4.521], [4, -8.804, 1.379, -58.38, 2.248], [4, -10.598, 0.687, -58.469, 4.825], [4, -11.475, 0.518, -58.674, 5.691], [4, -12.32, 0.315, -58.983, 4.067], [4, -13.123, 0.152, -59.39, 4.524], [160, -27, 0, 50, 0], [161, -3, -2e-3, 77, 3.142], [160, 6, 0, 55, 1.571], [160, 27, 0, 57, 3.142], [161, -26, -0.282, 73, 1.571], [79, 10, 0, 80.3, 3.142], [82, 10, 0, 46, 0], [79, 12, 0, 80.3, 3.142], [81, 12.1, 0, 46, 0], [79, 14, 0, 80.3, 3.142], [82, 14.2, 0, 46, 0], [79, 16, 0, 80.3, 3.142], [81, 16.3, 0, 46, 0], [79, 18, 0, 80.3, 3.142], [82, 18.4, 0, 46, 0], [79, 20, 0, 80.3, 3.142], [81, 20.5, 0, 46, 0], [83, 12, 0, 50.5, 0], [142, 13, 0, 77, 0], [83, 16, 0, 50.5, 0], [142, 18.4, 0, 77, 0], [83, 20, 0, 50.5, 0], [142, 23.8, 0, 77, 0], [52, 2.857, 0, 52.554, 2.313], [52, -19.951, -3e-3, 54.046, 4.622], [52, -5.369, -0.01, 55.544, 5.016], [52, -11.769, 0, 79.374, 4.14], [52, 4.236, 0, 42.82, 1.704], [52, -9.627, 0, 75.977, 1.364], [52, -14.14, 0, 80.916, 4.02], [52, -22.362, -0.208, 68.001, 3.412], [52, 1.867, 0, 58.027, 0.557], [52, -22.456, -0.089, 59.21, 5.417], [52, 2.055, 0, 56.102, 0.252], [52, 7.504, 0, 43.959, 4.391], [52, -22.934, 0, 51.394, 0.405], [52, -25.776, 0, 80.222, 4.141], [69, -27.823, 0, 65.943, 3.194], [69, -7.017, 0, 43.769, 4.159], [69, -6.501, -0.546, 63.934, 3.969], [69, -23.704, 0, 53.972, 4.374], [69, -18.58, 0, 44.713, 3.472], [69, -14.884, -2.042, 65.605, 4.602], [69, -23.95, 0, 43.393, 3.044], [69, -25.788, -9e-3, 66.087, 5.221], [61, -12.864, -1.496, 68.202, 1.185], [61, 2.766, 0, 63.532, 0.781], [61, -6.092, 0, 48.928, 2.647], [61, -15.75, 0, 47.977, 2.227], [61, -25.634, -0.014, 62.651, 1.62], [61, 3.978, 0, 71.596, 4.426], [61, 6.414, 0, 49.403, 2.868], [61, -4.764, -0.129, 66.099, 5.095], [61, -28.031, 0, 80.098, 3.737], [61, -6.295, 0, 80.556, 1.079], [37, 21.86, 0, 80.769, 2.699], [62, 29.147, 0, 61.201, 4.894], [62, -24.662, 0, 76.857, 0.028], [37, 2.232, 0, 42.314, 4.905], [47, 27.55, 0, 76.051, 1.086], [37, -2.697, 0, 68.382, 5.296], [47, 1.689, 0, 65.152, 6.18], [47, -8.203, -0.444, 69.174, 2.727], [47, -28.887, 0, 44.195, 0.393], [37, -4.877, 0, 49.52, 1.284], [62, 8.791, 0, 46.11, 5.831], [62, 5.817, 0, 77.566, 2.892], [62, 19.433, 0, 48.083, 3.881], [37, 22.078, 0.607, 66.972, 3.913], [62, 17.71, 1.171, 71.273, 1.283], [37, 24.291, 0, 54.646, 3.508], [37, 5.24, 0, 47.121, 2.929], [47, -29.389, 0, 54.504, 3.006], [47, -4.412, -0.035, 58.443, 3.654], [62, -29.088, 0, 45.618, 1.098], [37, 24.885, 0, 51.543, 1.307], [37, -9.536, -0.662, 58.355, 1.723], [19, 6.695, 0, 62.859, 1.971], [25, 28.326, 0, 43.397, 5.34], [5, -16.496, -1.874, 62.861, 1.696], [20, -26.595, 0, 44.979, 3.158], [19, 10.289, 0, 41.509, 2.312], [20, -12.998, 0, 81.9, 6.152], [25, -14.947, 0, 76.437, 2.046], [5, -0.091, 0, 42.162, 2.651], [25, -6.096, 0, 73.564, 0.825], [8, 15.463, 0, 46.92, 5.249], [25, -22.569, 0, 52.109, 3.264], [25, -21.203, 0, 77.647, 5.345], [6, 28.674, 0, 47.111, 2.501], [5, 0.65, 0, 47.022, 3.459], [8, -27.487, 0, 81.481, 2.408], [25, -24.018, 0, 44.659, 2.146], [10, 7.948, 0, 45.447, 2.665], [5, -30.285, 0, 81.646, 1.048], [8, -4.433, 0, 50.984, 4.364], [5, 4.945, 0, 78.433, 1.789], [5, 9.407, 0, 54.818, 2.952], [5, 5.406, 0, 75.858, 0.319], [20, -23.111, 0, 75.164, 1.424], [5, -10.722, -0.484, 70.96, 3.571], [5, -16.678, 0, 44.188, 2.636], [10, -7.977, 0, 49.462, 0.548], [10, -17.818, 0, 46.256, 2.069], [5, -5.901, -0.387, 63.923, 0.363], [6, -2.979, -0.011, 59.565, 5.488], [11, 23.905, 0, 61.357, 4.829], [10, 0.047, 0, 62.868, 0.776], [25, -22.15, 0, 72.864, 1.917], [10, 17.879, 0, 49.735, 5.784], [10, 0.087, 0, 68.225, 3.609], [5, 0.306, 0, 81.455, 3.538], [19, 1.997, 0, 62.38, 0.898], [25, -12.06, 0, 46.55, 0.446], [10, -17.303, 0, 79.723, 0.839], [6, 18.736, 1.591, 68.569, 0.736], [25, 11.129, 0, 57.655, 1.778], [19, -6.571, 0, 48.993, 3.831], [10, 5.293, 0, 81.877, 2.971], [20, 3.726, 0, 73.8, 1.987], [19, 6.436, 0, 41.557, 2.562], [20, 23.969, 0.09, 70.075, 2.582], [10, 22.983, 0, 74.621, 1.293], [11, 20.075, 0, 52.166, 2.885], [11, -18.439, -0.306, 71.442, 5.232], [5, 6.149, 0, 43.035, 1.604], [25, -21.598, -0.427, 66.655, 4.483], [11, -10.403, -0.6, 57.687, 3.929], [8, -15.706, -0.311, 55.606, 5.306], [25, 10.091, 0, 49.534, 4.358], [5, -16.509, -1.395, 60.262, 5.189], [10, 1.978, 0, 77.386, 1.147], [10, 15.61, 1.385, 70.588, 4.505], [10, -6.459, -0.268, 58.849, 4.745], [25, -11.977, -0.08, 54.386, 5.082], [11, 22.995, 0, 81.325, 5.278], [5, 1.936, 0, 61.352, 2.53], [11, -18.698, -1.013, 60.685, 4.084], [5, -27.969, 0, 41.079, 1.926], [10, 2.737, 0, 72.726, 5.949], [10, 9.905, 0, 79.232, 2.016], [19, 8.855, 0, 73.891, 5.29], [6, 6.924, 0, 64.936, 5.08], [10, 22.069, 0.152, 72.372, 2.969], [6, 7.377, 0, 48.873, 1.734], [20, -7.194, 0, 50.245, 2.211], [20, 21.071, 0.602, 64.716, 2.231], [5, -14.048, -1.941, 61.677, 0.885], [10, -24.628, 0, 55.275, 5.17], [10, -17.816, -0.016, 53.808, 1.98], [25, -26.724, 0, 55.531, 5.758], [11, -24.103, 0, 53.132, 2.067], [10, 2.426, 0, 42.804, 2.737], [10, 29.536, 0, 62.37, 4.476], [8, 7.992, 0, 62.051, 4.505], [47, -20, 0, 44, 0.416], [47, -17.9, 0, 45.4, 5.98], [47, -15.8, 0, 44, 3.055], [47, -13.7, 0, 45.4, 4.176], [47, -11.6, 0, 44, 1.797], [47, -9.5, 0, 45.4, 3.653], [47, -5.3, 0, 45.4, 3.021], [47, -3.2, 0, 44, 4.971], [176, 17.925, 0, 59.122, 1.407, -1, [1, -30, 30, 42, 81, 1.043, 2.296, 1.352]], [176, -23.192, -0.152, 63.894, 0.223, -1, [1, -30, 30, 42, 81, 0.508, 4.774, 1.529]], [170, 13.566, 0, 79.272, 3.548, -1, [1, -30, 30, 42, 81, 0.176, 1.153, 1.677]], [170, -15.731, -0.033, 74.961, 0.53, -1, [1, -30, 30, 42, 81, 0.258, 5.833, 1.564]], [170, 25.754, 0, 71.25, 4.286, -1, [1, -30, 30, 42, 81, 2.988, 0.641, 1.215]], [176, 8.351, 0, 73.644, 5.951, -1, [1, -30, 30, 42, 81, 2.361, 2.136, 1.555]], [176, -23.378, 0, 57.039, 5.114, -1, [1, -30, 30, 42, 81, 9e-3, 0.572, 1.632]], [170, 22.864, 0.187, 70.548, 4.796, -1, [1, -30, 30, 42, 81, 2.421, 5.596, 1.506]], [175, -20.11, -0.768, 61.734, 2.484, -1, [1, -30, 30, 42, 81, 2.404, 0.629, 1.407]], [175, -13.661, -1.601, 67.894, 0.175, -1, [1, -30, 30, 42, 81, 2.866, 1.578, 1.485]], [170, -17.026, 0, 44.87, 5.226, -1, [1, -30, 30, 42, 81, 0.199, 0.79, 1.441]], [10, 13.359, 0.575, 71.646, 1.658], [10, 12.824, 0.303, 72.37, 2.104], [10, 12.219, 0.159, 73.036, 2.926], [10, 11.551, 0.101, 73.639, 3.913], [10, 10.826, 0.037, 74.172, 5.521], [10, 10.051, 0, 74.63, 5.862], [10, 9.234, 0, 75.008, 3.251], [10, 8.384, 0, 75.303, 5.942], [10, 7.508, 0, 75.512, 4.337], [10, 6.616, 0, 75.632, 0.509], [5, 16.302, 0, 54.658, 0.256], [5, 15.969, 0, 53.822, 0.077], [5, 15.721, 0, 52.956, 0.263], [5, 15.561, 0, 52.071, 5.716], [5, 15.617, 0, 49.38, 3.017], [5, 15.814, 0, 48.502, 2.775], [5, 16.098, 0, 47.648, 4.381], [18, -14.854, -0.086, 54.206, 5.979], [18, -15.738, -0.086, 54.373, 1.514], [18, -16.635, -0.063, 54.45, 4.234], [18, -17.535, -0.036, 54.437, 4.516], [18, -18.429, -0.019, 54.335, 2.135], [18, -19.308, -9e-3, 54.143, 2.04], [18, -20.988, 0, 53.503, 0.313], [18, -21.772, 0, 53.06, 6.148], [18, 16.377, 0, 54.231, 1.734], [18, 15.967, 0, 55.032, 0.4], [18, 15.48, 0, 55.789, 4.239], [18, 14.919, 0, 56.493, 1.586], [18, 14.29, 0, 57.137, 0.503], [18, 13.601, 0, 57.715, 0.935], [18, 12.857, 0, 58.222, 4.719], [18, 12.066, 0, 58.652, 0.382], [18, 11.236, 0, 59, 2.14], [18, 10.376, 0, 59.264, 3.302], [5, 6.023, 0, 61.977, 2.401], [5, 5.83, 0, 61.098, 1.93], [5, 5.725, 0, 60.204, 0.389], [5, 5.711, 0, 59.304, 1.503], [5, 5.786, 0, 58.407, 2.843], [5, 5.951, 0, 57.522, 1.351], [145, -49, 0, -24, 1.571], [146, -74, 0, -22, -1.571], [147, -49, 0, 0, 1.571], [148, -74, 0, 2, -1.571], [149, -49, 0, 24, 1.571], [150, -74, 0, 25, -1.571], [53, -45.775, 0, -11.942, 0.828], [48, -48.817, 0, -11.098, 2.475], [68, -45.505, 0, -13.965, 3.478], [88, -55.381, 0, -14.521, 3.323], [38, -61.934, 0, -9.626, 0.821], [84, -47.677, 0, -13.457, 0.454], [68, -51.006, 0, -13.324, 0.058], [30, -46.2, 0, -14.412, 5.884], [30, -52.356, 0, -12.851, 1.307], [68, -45.816, 0, -8.792, 2.667], [84, -57.887, 0, -13.06, 5.812], [50, -49.269, 0, -12.482, 1.927], [27, -53.405, 0, -12.214, 3.329], [33, -58.826, 0, -15.084, 1.978], [14, -50.661, 0, -10.788, 0.809], [48, -49.908, 0, -15.447, 0.155], [33, -51.795, 0, -12.627, 2.512], [50, -53.799, 0, -9.017, 0.451], [68, -59.183, 0, -11.184, 2.772], [31, -61.339, 0, -9.385, 1.623], [85, -54.547, 0, -11.23, 2.898], [61, -54.48, 0, -10.138, 1.041], [49, -44.101, 0, -10.079, 5.866], [75, -67.94, 0, -13.741, 3.426], [38, -72.982, 0, -8.512, 1.525], [73, -70.272, 0, -11.111, 4.991], [27, -70.946, 0, -6.567, 4.524], [32, -67.645, 0, -12.262, 0.071], [27, -64.051, 0, -13.644, 3.003], [29, -80.201, 0, -7.185, 4.1], [73, -79.793, 0, -8.333, 0.365], [33, -70.117, 0, -13.362, 0.314], [49, -63.068, 0, -10.25, 4.325], [33, -77.999, 0, -11.953, 4.432], [28, -72.923, 0, -6.541, 2.907], [74, -74.985, 0, -12.787, 6.22], [27, -78.854, 0, -12.63, 3.671], [68, -65.614, 0, -11.026, 4.897], [33, -71.851, 0, -6.102, 0.309], [73, -76.235, 0, -11.087, 3.25], [32, -79.28, 0, -10.011, 3.079], [68, -71.662, 0, -11.063, 4.806], [28, -76.074, 0, -7.795, 4.214], [55, -64.639, 0, -6.403, 2.913], [50, -77.614, 0, -8.818, 5.207], [55, -75.087, 0, -9.772, 4.068], [48, -53.877, 0, 13.431, 3.073], [74, -50.012, 0, 9.184, 1.263], [48, -53.075, 0, 9.772, 2.944], [74, -51.878, 0, 12.612, 3.754], [31, -50.647, 0, 14.341, 1.226], [34, -49.29, 0, 11.848, 0.965], [15, -60.23, 0, 13.051, 2.1], [50, -49.93, 0, 14.729, 1.464], [48, -49.521, 0, 12.806, 0.903], [55, -56.404, 0, 14.573, 4.869], [68, -46.739, 0, 13.073, 2.326], [53, -55.677, 0, 11.953, 4.446], [84, -55.066, 0, 10.488, 4.372], [68, -61.372, 0, 10.956, 2.72], [31, -61.835, 0, 9.018, 4.364], [31, -57.766, 0, 15.345, 5.295], [56, -55.496, 0, 14.23, 3.387], [48, -54.154, 0, 9.265, 5.652], [44, -45.578, 0, 13.318, 2.772], [84, -47.198, 0, 14.575, 5.992], [56, -57.53, 0, 14.195, 2.502], [28, -45.138, 0, 12.021, 0.143], [15, -58.492, 0, 14.143, 5.769], [14, -50.125, 0, 11.299, 0.405], [28, -73.003, 0, 11.483, 1.303], [88, -73.615, 0, 15.272, 2.026], [55, -76.88, 0, 16.205, 0.419], [30, -74.32, 0, 11.154, 2.213], [48, -76.776, 0, 13.271, 4.337], [53, -77.933, 0, 11.391, 2.075], [75, -68.897, 0, 13.822, 5.632], [53, -75.88, 0, 11.134, 0.567], [48, -67.533, 0, 15.918, 1.7], [38, -65.414, 0, 10.828, 3.874], [45, -68.965, 0, 11.459, 4.962], [15, -66.926, 0, 11.725, 3.67], [27, -66.342, 0, 12.108, 4.739], [44, -79.352, 0, 16.235, 3.566], [74, -80.559, 0, 11.189, 1.817], [34, -70.106, 0, 16.639, 2.021], [33, -63.24, 0, 11.38, 0.047], [49, -63.912, 0, 12.566, 4.382], [68, -65.393, 0, 15.179, 5.586], [33, -74.811, 0, 14.405, 4.822], [28, -71.484, 0, 14.16, 0.996], [68, -74.598, 0, 13.209, 5.45], [85, -79.425, 0, 13.429, 6.249], [44, -70.682, 0, 16.835, 0.362], [30, -65.664, 0, -31.551, 3.47], [48, -52.546, 0, -31.61, 4.485], [31, -54.098, 0, -31.408, 4.073], [33, -79.514, 0, -31.161, 5.908], [73, -68.816, 0, -31.892, 4.295], [61, -66.794, 0, -31.416, 4.33], [49, -49.999, 0, -31.164, 3.821], [85, -75.753, 0, -31.581, 0.855], [32, -54.79, 0, -31.556, 5.625], [48, -47.138, 0, -31.17, 1.216], [53, -67.806, 0, -31.751, 2.297], [84, -80.244, 0, -31.425, 4.886], [27, -71.354, 0, -31.23, 4.548], [34, -70.045, 0, -31.039, 4.239], [88, -56.264, 0, -31.223, 4.363], [56, -62.056, 0, -31.605, 3.35], [49, -73.516, 0, -31.853, 2.681], [44, -49.17, 0, -31.777, 1.321], [29, -46.501, 0, -31.111, 5.139], [85, -63.578, 0, -31.933, 1.222], [49, -69.49, 0, -31.12, 5.804], [44, -45.179, 0, -31.536, 2.293], [34, -64.2, 0, -31.088, 1.274], [48, -57.266, 0, -31.329, 5.36], [77, -42.2, 0, -30, 1.571], [77, -42.2, 0, -25.8, 1.571], [114, -80.8, 0, -24.9, 0.71], [77, -42.2, 0, -21.6, 1.571], [77, -42.2, 0, -17.4, 1.571], [114, -80.8, 0, -16.7, 0.416], [77, -42.2, 0, -13.2, 1.571], [77, -42.2, 0, -9, 1.571], [114, -80.8, 0, -8.5, 0.832], [77, -42.2, 0, -4.8, 1.571], [77, -42.2, 0, -0.6, 1.571], [114, -80.8, 0, -0.3, 1.753], [77, -42.2, 0, 3.6, 1.571], [77, -42.2, 0, 7.8, 1.571], [114, -80.8, 0, 7.9, 3.705], [77, -42.2, 0, 12, 1.571], [77, -42.2, 0, 16.2, 1.571], [114, -80.8, 0, 16.1, 0.423], [77, -42.2, 0, 20.4, 1.571], [77, -42.2, 0, 24.6, 1.571], [114, -80.8, 0, 24.3, 1.394], [77, -42.2, 0, 28.8, 1.571], [101, -60, 0, -18, 3.88], [101, -63.6, 0, -18, 2.206], [101, -67.2, 0, -18, 1.982], [101, -60, 0, 18, 2.811], [101, -63.6, 0, 18, 3.352], [101, -67.2, 0, 18, 5.866], [101, -70.8, 0, 18, 3.743], [101, -74.4, 0, 18, 0.198], [101, -78, 0, 18, 0.028], [123, -44.5, 0, -17, 0], [124, -44.5, 0, 17.5, 0], [125, -64, 0, -8, 1.2], [7, -59.52, 0, 19.53, 5.956], [15, -80.517, 0, -1.577, 3.185], [35, -60.088, 0, 3.179, 3.658], [14, -66.148, 0, 17.514, 2.515], [13, -43.784, 0, -12.567, 2.251], [16, -66.37, 0, -9.874, 1.733], [14, -58.781, 0, -4.874, 5.388], [7, -57.214, 0, 9.321, 4.117], [16, -65.998, 0, -2.01, 4.386], [14, -62.3, 0, -22.711, 3.744], [14, -77.474, 0, -30.844, 0.212], [7, -49.533, 0, 15.622, 1.527], [15, -55.495, 0, 9.673, 2.459], [34, -58.732, 0, 19.518, 6.245], [14, -68.888, 0, 18.29, 0.649], [16, -74.07, 0, 19.472, 4.118], [34, -66.729, 0, 3.834, 1.741], [35, -53.881, 0, -29.715, 5.096], [34, -56.442, 0, -5.404, 4.669], [15, -70.129, 0, 27.458, 1.15], [14, -54.675, 0, 13.653, 0.205], [35, -56.094, 0, -23.835, 2.649], [14, -78.334, 0, 10.251, 1.027], [15, -60.939, 0, 18.082, 5.734], [14, -53.979, 0, 10.723, 2.601], [7, -66.309, 0, -27.999, 6.219], [16, -60.491, 0, -29.044, 1.177], [16, -74.966, 0, 17.247, 1.277], [34, -53.341, 0, -8.801, 4.864], [35, -61.744, 0, 28.221, 4.218], [35, -55.979, 0, -18.401, 5.192], [35, -55.581, 0, 25.208, 0.216], [14, -79.896, 0, 16.214, 4.898], [13, -53.606, 0, -24.952, 0.76], [16, -55.746, 0, -8.989, 5.102], [16, -64.099, 0, 3.579, 5.073], [13, -47.92, 0, -7.044, 1.443], [7, -75.945, 0, -30.565, 3.371], [14, -71.91, 0, -10.211, 5.118], [13, -79.497, 0, -13.123, 2.858], [15, -43.171, 0, -20.452, 1.562], [34, -50.453, 0, -12.638, 0.608], [34, -60.308, 0, 10.257, 3.312], [19, -69.895, 0, -23.869, 3.899], [5, -60.778, 0, -10.388, 0.231], [5, -60.391, 0, -21.922, 1.027], [6, -63.155, 0, -18.529, 2.825], [19, -55.994, 0, -17.608, 6.16], [20, -59.525, 0, -21.774, 5.949], [19, -46.406, 0, -12.68, 0.479], [19, -43.519, 0, 12.498, 0.194], [5, -44.149, 0, -24.228, 1.128], [11, -60.995, 0, -20.451, 1.193], [10, -64.197, 0, 7.528, 4.295], [20, -56.231, 0, 27.249, 2.938], [5, -53.944, 0, 6.263, 5.417], [6, -75.55, 0, 10.6, 3.528], [11, -66.429, 0, 19.706, 0.201], [5, -56.771, 0, 8.309, 2.478], [10, -73.634, 0, 9.656, 3.214], [5, -58.781, 0, -1.56, 4.588], [5, -76.901, 0, -14.03, 0.264], [19, -59.716, 0, -8.924, 3.456], [20, -78.378, 0, 16.099, 1.074], [174, -66.545, 0, 12, 4.252, -1, [1, -81, -43, -15, 15, 0.257, 0.059, 1.41]], [172, -53.409, 0, 12, 5.025, -1, [1, -81, -43, -15, 15, 0.386, 1.059, 1.556]], [173, -70.248, 0, 12, 2.251, -1, [1, -81, -43, -15, 15, 1.09, 1.575, 1.493]], [172, -45.249, 0, -12, 0.178, -1, [1, -81, -43, -15, 15, 0.222, 4.674, 1.367]], [172, -69.713, 0, -12, 4.228, -1, [1, -81, -43, -15, 15, 0.91, 0.02, 1.345]], [166, -51.973, 0, -12, 2.79, -1, [1, -81, -43, -15, 15, 2.568, 1.712, 1.488]], [168, -57.889, 0, 12, 5.655, -1, [1, -81, -43, -15, 15, 1.756, 4.816, 1.618]], [166, -67.806, 0, -12, 5.98, -1, [1, -81, -43, -15, 15, 0.692, 2.236, 1.576]], [39, -56.686, 0, -0.35, 5.09, -1, [2, -81, -43, -16, 16, 0.797, 5.15, 0.5]], [39, -79.272, 0, 1.987, 0.406, -1, [2, -81, -43, -16, 16, 0.746, 0.391, 0.766]], [39, -77.586, 0, 14.013, 0.336, -1, [2, -81, -43, -16, 16, 1.29, 4.624, 0.832]], [39, -60.17, 0, -4.244, 3.097, -1, [2, -81, -43, -16, 16, 2.113, 4.205, 0.853]], [39, -57.944, 0, -8.875, 1.985, -1, [2, -81, -43, -16, 16, 0.822, 3.561, 0.756]], [152, 48, 0, -23, -1.571], [155, 62, 0, -23, 3.142], [151, 50, 0, -1, -1.571], [158, 68, 0, 0, 0], [159, 77, 0, -26, 0], [154, 50, 0, 22, -1.571], [156, 71, 0, 24, 0], [153, 60, 0, -9, 0], [91, 58.6, 0, 11.6, 0], [53, 58, 0, -31, 2.722], [60, 60, 0, 13.3, 3.217], [91, 60.1, 0, 11.6, 0], [53, 59.4, 0, -31, 2.167], [60, 60.9, 0, 13.3, 2.405], [91, 61.6, 0, 11.6, 0], [53, 60.8, 0, -31, 0.393], [60, 61.8, 0, 13.3, 3.9], [91, 63.1, 0, 11.6, 0], [53, 62.2, 0, -31, 0.779], [60, 62.7, 0, 13.3, 1.595], [91, 64.6, 0, 11.6, 0], [53, 63.6, 0, -31, 2.94], [60, 63.6, 0, 13.3, 6.153], [91, 66.1, 0, 11.6, 0], [53, 65, 0, -31, 5.316], [60, 64.5, 0, 13.3, 0.516], [91, 67.6, 0, 11.6, 0], [53, 66.4, 0, -31, 5.602], [60, 65.4, 0, 13.3, 0.371], [94, 60, 0, 32, 0], [94, 80, 0, -10, 1.57], [48, 63.333, 0, 23.727, 0.085], [51, 60.857, 0, 7.574, 4.777], [48, 68.396, 0, -17.736, 4.946], [60, 81.394, 0, -7.213, 1.435], [57, 81.387, 0, -17.916, 1.946], [57, 66.071, 0, 29.581, 5.873], [57, 81.781, 0, -23.926, 4.164], [60, 77.437, 0, 4.645, 3.868], [57, 73.647, 0, 10.689, 4.672], [48, 73.533, 0, 9.574, 5.438], [51, 74.758, 0, 14.302, 5.937], [60, 78.955, 0, -5.857, 1.844], [48, 70.584, 0, 9.486, 0.903], [51, 77.72, 0, -21.692, 4.506], [51, 60.524, 0, 26.334, 5.621], [57, 60.8, 0, 14.297, 6.094], [60, 57.341, 0, 11.794, 4.506], [51, 59.021, 0, 24.4, 3.18], [57, 70.754, 0, -29.339, 3.403], [57, 62.222, 0, 26.149, 2.75], [60, 61.639, 0, 17.108, 1.027], [48, 69.491, 0, -22.898, 4.632], [57, 73.231, 0, -12.193, 3.107], [51, 61.345, 0, 30.811, 3.226], [51, 72.993, 0, 10.315, 0.758], [60, 70.444, 0, -9.998, 5.775], [57, 77.573, 0, -13.964, 4.984], [60, 80.604, 0, 16.476, 0.708], [60, 75.787, 0, -18.597, 4.555], [48, 68.024, 0, 19.624, 1.513], [57, 70.507, 0, -21.298, 4.936], [4, 75.528, 0, -2.34, 3.234], [20, 57.483, 0, 28.771, 2.866], [4, 74.771, 0, 28.849, 1.813], [53, 59.544, 0, 4.943, 0.079], [46, 42.371, 0, -1.804, 0.976], [11, 59.672, 0, 26.603, 0.204], [4, 62.637, 0, -17.158, 4.476], [53, 65.092, 0, 15.375, 1.681], [53, 70.208, 0, -13.33, 5.645], [29, 72.368, 0, 28.338, 2.353], [32, 61.893, 0, 20.771, 4.197], [32, 52.968, 0, 13.341, 4.248], [11, 77.844, 0, 8.352, 2.545], [4, 42.387, 0, 20.625, 2.854], [32, 59.212, 0, 18.016, 0.118], [4, 55.733, 0, -23.616, 0.103], [20, 80.723, 0, 21.688, 4.929], [29, 53.705, 0, 9.061, 0.775], [32, 66.386, 0, 24.334, 0.67], [29, 44.438, 0, -15.601, 0.099], [4, 51.635, 0, -8.822, 4.541], [20, 56, 0, -28, 2.648], [4, 57.83, 0, 9.926, 2.887], [32, 81.819, 0, -8.564, 1.914], [11, 77.843, 0, -5.216, 3.081], [46, 75.779, 0, 28.593, 4.129], [46, 79.285, 0, 12.62, 0.651], [20, 54.62, 0, -8.847, 0.293], [29, 54.955, 0, -7.142, 0.3], [32, 69.564, 0, -24.948, 3.724], [4, 63.973, 0, 15.585, 1.461], [53, 79.422, 0, 12.096, 3.461], [4, 43.198, 0, -15.672, 1.114], [53, 79.097, 0, 11.295, 2.069], [29, 80.158, 0, 9.243, 2.866], [32, 75.669, 0, -29.863, 3.778], [29, 59.952, 0, 22.789, 3.612], [4, 45.046, 0, 25.792, 0.974], [29, 60.857, 0, 19.24, 0.811], [46, 75.221, 0, 29.518, 5.968], [4, 58.054, 0, -28.69, 1.945], [4, 54.955, 0, -30.456, 3.121], [46, 47.235, 0, -29.102, 3.757], [46, 64.852, 0, 14.293, 0.569], [46, 54.304, 0, 22.287, 5.677], [29, 47.007, 0, -7.89, 2.916], [29, 54.315, 0, -30.562, 2.989], [29, 69.744, 0, 29.619, 4.385], [32, 57.636, 0, 19.725, 5.288], [11, 48.706, 0, -13.812, 5.383], [46, 55.066, 0, 17.95, 2.979], [11, 78.283, 0, -13.916, 2.408], [32, 58.914, 0, -0.148, 1.671], [32, 56.779, 0, -3.418, 3.884], [29, 66.293, 0, -17.23, 0.782], [29, 64.67, 0, 17.989, 3.772], [4, 74.037, 0, 3.842, 3.306], [11, 58.149, 0, -14.009, 0.215], [6, 76.298, 0, 24.351, 3.519], [8, 80.101, 0, 7.021, 0.241], [5, 76.195, 0, 4.909, 2.896], [5, 76.578, 0, 10.005, 0.723], [5, 41.276, 0, -22.027, 1.258], [10, 77.301, 0, 6.549, 6.084], [5, 79.408, 0, -4.795, 3.45], [20, 73.938, 0, 28.578, 1.398], [19, 42.164, 0, -10.543, 2.928], [11, 44.092, 0, -9.604, 0.498], [6, 77.911, 0, 19.766, 2.059], [19, 67.865, 0, 30.488, 0.827], [5, 73.555, 0, 11.645, 3.796], [8, 42.402, 0, -18.409, 1.627], [19, 65.449, 0, -14.66, 2.074], [19, 53.324, 0, 7.715, 5.429], [19, 47.282, 0, 5.892, 1.893], [5, 66.424, 0, -29.301, 2.13], [5, 41.955, 0, 1.604, 2.892], [5, 66.042, 0, 13.958, 3.132], [20, 61.479, 0, 9.645, 3.253], [19, 45.786, 0, 11.128, 5.623], [11, 74.655, 0, -15.018, 4.241], [19, 66.146, 0, 26.106, 1.516], [20, 59.93, 0, 27.409, 2.497], [6, 77.081, 0, 21.681, 5.025], [19, 81.152, 0, -15.879, 5.168], [19, 58.87, 0, 3.661, 5.838], [5, 77.717, 0, 0.32, 0.984], [19, 69.835, 0, 10.791, 0.653], [5, 43.449, 0, -2.443, 4.238], [5, 55.54, 0, -12.131, 4.183], [11, 66.419, 0, 26.073, 4.552], [6, 47.159, 0, 9.699, 1.591], [5, 57.146, 0, 16.218, 2.916], [5, 67.138, 0, 7.054, 3.015], [6, 42.521, 0, -7.576, 5.895], [5, 75.421, 0, 1.624, 1.11], [5, 54.555, 0, 23.664, 1.203], [141, 80, 0, 13, -1.57], [80, 56.5, 0, -16, 1.57], [78, 43, 0, 11, 0], [80, 56.5, 0, -14.1, 1.57], [78, 44.1, 0, 11, 0], [78, 45.2, 0, 11, 0], [78, 46.3, 0, 11, 0], [78, 47.4, 0, 11, 0], [168, 58.617, 0, -1.916, 2.786, -1, [1, 41, 82, -14, 14, 1.924, 1.343, 1.361]], [174, 75.761, 0, -8.96, 0.732, -1, [1, 41, 82, -14, 14, 1.663, 1.088, 1.54]], [166, 61.507, 0, 10.311, 1.25, -1, [1, 41, 82, -14, 14, 2.123, 0.542, 1.484]], [166, 75.251, 0, -4.205, 2.848, -1, [1, 41, 82, -14, 14, 1.157, 0.689, 1.301]], [174, 60.62, 0, 13.586, 5.661, -1, [1, 41, 82, -14, 14, 2.76, 1.534, 1.319]], [174, 60.645, 0, 7.879, 3.288, -1, [1, 41, 82, -14, 14, 2.418, 2.619, 1.558]], [166, 75.677, 0, -5.07, 2.568, -1, [1, 41, 82, -14, 14, 1.652, 0.2, 1.497]], [171, 76.732, 0, 13.181, 4.73, -1, [1, 41, 82, -14, 14, 1.884, 3.283, 1.667]], [171, 59.965, 0, 0.435, 6.121, -1, [1, 41, 82, -14, 14, 1.101, 4.353, 1.61]], [170, 58.989, 0, 8.04, 3.909, -1, [1, 41, 82, -14, 14, 2.082, 4.59, 1.15]], [157, -71, 0, -70, 0.6], [147, -50, 0, -74, 0], [24, -78, 0, -47, 4.143], [24, -78, 0, -48.6, 3.758], [17, -78, 0, -50.2, 1.709], [17, -78, 0, -51.8, 1.45], [23, -78, 0, -53.4, 5.77], [23, -78, 0, -55, 3.862], [24, -76.3, 0, -47, 5.167], [24, -76.3, 0, -48.6, 4.12], [17, -76.3, 0, -50.2, 2.272], [17, -76.3, 1e-3, -51.8, 4.684], [23, -76.3, 9e-3, -53.4, 1.761], [23, -76.3, 0.013, -55, 0.225], [24, -74.6, 1e-3, -47, 5.302], [24, -74.6, 5e-3, -48.6, 5.377], [17, -74.6, 0.025, -50.2, 4.351], [17, -74.6, 0.026, -51.8, 2.663], [23, -74.6, 0.052, -53.4, 0.537], [23, -74.6, 0.066, -55, 2.813], [24, -72.9, 1e-3, -47, 4.076], [24, -72.9, 0.012, -48.6, 5.762], [17, -72.9, 0.037, -50.2, 0.652], [17, -72.9, 0.077, -51.8, 3.189], [23, -72.9, 0.118, -53.4, 1.317], [23, -72.9, 0.156, -55, 4.344], [24, -71.2, 0.017, -47, 4.797], [24, -71.2, 0.071, -48.6, 5.886], [17, -71.2, 0.121, -50.2, 3.881], [17, -71.2, 0.186, -51.8, 4.171], [23, -71.2, 0.264, -53.4, 0.694], [23, -71.2, 0.313, -55, 1.459], [24, -69.5, 0.044, -47, 3.917], [24, -69.5, 0.12, -48.6, 5.086], [17, -69.5, 0.214, -50.2, 2.088], [17, -69.5, 0.304, -51.8, 2.653], [23, -69.5, 0.403, -53.4, 1.385], [23, -69.5, 0.48, -55, 1.546], [24, -67.8, 0.082, -47, 1.099], [24, -67.8, 0.19, -48.6, 0.472], [17, -67.8, 0.306, -50.2, 4.145], [17, -67.8, 0.441, -51.8, 0.396], [23, -67.8, 0.555, -53.4, 0.481], [23, -67.8, 0.653, -55, 0.176], [24, -66.1, 0.126, -47, 1.145], [24, -66.1, 0.263, -48.6, 2.55], [17, -66.1, 0.402, -50.2, 3.983], [17, -66.1, 0.551, -51.8, 1.864], [23, -66.1, 0.691, -53.4, 2.306], [23, -66.1, 0.799, -55, 1.965], [67, -46, 0, -44, 1.57], [67, -47.7, 0, -44, 1.57], [67, -49.4, 0, -44, 1.57], [67, -46, 0, -45.6, 1.57], [67, -47.7, 0, -45.6, 1.57], [67, -49.4, 0, -45.6, 1.57], [67, -51.1, 0, -45.6, 1.57], [67, -52.8, 0, -45.6, 1.57], [67, -46, 0, -47.2, 1.57], [67, -47.7, 0, -47.2, 1.57], [67, -49.4, 0, -47.2, 1.57], [67, -51.1, 0, -47.2, 1.57], [108, -62, 0.012, -43.5, 0.069], [108, -57, 1e-3, -43.5, 1.761], [108, -52, 0, -43.5, 4.976], [77, -80, 0, -41.6, 0], [77, -78.25, 0, -41.6, 0], [77, -76.5, 0, -41.6, 0], [77, -74.75, 0, -41.6, 0], [77, -73, 0, -41.6, 0], [77, -71.25, 0, -41.6, 0], [77, -69.5, 0, -41.6, 0], [77, -67.75, 0, -41.6, 0], [77, -66, 0, -41.6, 0], [77, -64.25, 0, -41.6, 0], [77, -62.5, 0, -41.6, 0], [77, -60.75, 0, -41.6, 0], [77, -59, 0, -41.6, 0], [77, -57.25, 0, -41.6, 0], [77, -55.5, 0, -41.6, 0], [77, -53.75, 0, -41.6, 0], [77, -52, 0, -41.6, 0], [77, -50.25, 0, -41.6, 0], [77, -48.5, 0, -41.6, 0], [77, -46.75, 0, -41.6, 0], [77, -45, 0, -41.6, 0], [77, -43.25, 0, -41.6, 0], [104, -43.68, 0, -53.646, 2.914, -1, [2, -66, -42, -69, -50, 0.941, 2.978, 0.724]], [104, -43.026, 0, -50.232, 1.094, -1, [2, -66, -42, -69, -50, 0.155, 5.183, 0.77]], [104, -46.347, 0, -57.428, 5.607, -1, [2, -66, -42, -69, -50, 1.937, 1.549, 0.992]], [104, -45.98, 0, -62.01, 2.842, -1, [2, -66, -42, -69, -50, 1.803, 1.644, 0.726]], [104, -61.201, 1.047, -58.775, 5.842, -1, [2, -66, -42, -69, -50, 0.072, 1.682, 0.517]], [71, -51.658, 0.059, -66.026, 1.212, -1, [2, -66, -42, -69, -50, 1.141, 2.504, 0.572]], [71, -46.499, 0, -58.332, 2.569, -1, [2, -66, -42, -69, -50, 0.853, 0.522, 0.612]], [71, -47.992, 0.031, -58.504, 2.675, -1, [2, -66, -42, -69, -50, 2.914, 3.923, 0.674]], [71, -60.517, 1.013, -59.905, 3.925, -1, [2, -66, -42, -69, -50, 1.289, 1.775, 0.714]], [71, -60.298, 1.034, -58.183, 4.976, -1, [2, -66, -42, -69, -50, 2.446, 1.255, 0.729]], [71, -44.987, 0, -63.654, 4.568, -1, [2, -66, -42, -69, -50, 0.473, 4.551, 0.585]], [71, -59.397, 0.449, -50.117, 2.577, -1, [2, -66, -42, -69, -50, 1.791, 3.399, 0.826]], [71, -61.621, 0.796, -52.975, 4.766, -1, [2, -66, -42, -69, -50, 2.375, 5.537, 0.654]], [71, -56.014, 0.648, -55.651, 0.139, -1, [2, -66, -42, -69, -50, 0.642, 4.209, 0.582]], [72, -44.722, 0, -54.722, 5.221, -1, [2, -66, -42, -69, -50, 0.701, 0.15, 0.984]], [72, -59.439, 0.9, -54.878, 4.533, -1, [2, -66, -42, -69, -50, 0.055, 1.847, 0.587]], [72, -53.788, 0.395, -54.578, 0.362, -1, [2, -66, -42, -69, -50, 0.434, 4.469, 0.919]], [72, -48.95, 0.052, -59.249, 0.903, -1, [2, -66, -42, -69, -50, 1.52, 4.998, 0.754]], [72, -52.952, 0.21, -52.279, 1.244, -1, [2, -66, -42, -69, -50, 2.755, 1.222, 0.744]], [72, -44.213, 0, -50.947, 5.238, -1, [2, -66, -42, -69, -50, 1.234, 3.411, 0.527]], [72, -55.414, 0.483, -53.63, 1.43, -1, [2, -66, -42, -69, -50, 1.654, 3.373, 0.749]], [105, -53.218, 0.309, -54.068, 0.531, -1, [2, -66, -42, -69, -50, 2.121, 2.422, 0.836]], [105, -43.923, 0, -53.847, 1.393, -1, [2, -66, -42, -69, -50, 0.079, 0.725, 0.853]], [105, -53.702, 0.439, -59.866, 2.134, -1, [2, -66, -42, -69, -50, 1.503, 1.244, 0.88]], [178, -61.526, 0.707, -63.928, 3.169, -1, [1, -80, -42, -68, -42, 1.559, 4.449, 1.311]], [178, -77.09, 1e-3, -63.021, 0.191, -1, [1, -80, -42, -68, -42, 2.628, 3.931, 1.422]], [178, -48.125, 0, -45.756, 3.335, -1, [1, -80, -42, -68, -42, 2.164, 1.391, 1.142]], [178, -66.072, 0.545, -64.112, 2.767, -1, [1, -80, -42, -68, -42, 0.3, 0.862, 1.618]], [36, -76.268, 0, -71.065, 3.239], [59, -64.471, 0.137, -46.729, 3.28], [59, -76.132, 0, -45.797, 2.292], [36, -52.437, 0.068, -49.687, 3.52], [36, -60.304, 0, -74.902, 4.206], [64, -69.308, 0.166, -66.373, 5.353], [36, -57.456, 0, -80.59, 5.251], [36, -63.07, 0.93, -61.309, 0.751], [59, -62.567, 1.083, -57.174, 0.298], [64, -64.634, 7e-3, -43.163, 2.739], [59, -48.709, 0, -80.1, 4.173], [100, -43.197, 0, -70.035, 3.791], [59, -49.418, 0, -79.362, 1.984], [36, -59.269, 2e-3, -42.501, 2.767], [36, -77.889, 0, -73.163, 0.791], [100, -44.331, 0, -61.215, 1.488], [59, -42.598, 0, -78.818, 5.757], [59, -63.15, 7e-3, -72.536, 5.542], [59, -56.785, 0, -79.764, 4.109], [100, -49.05, 0, -67.691, 4.706], [64, -73.168, 0, -76.497, 4.515], [100, -57.609, 0, -73.669, 3.405], [36, -53.613, 0.406, -60.743, 2.528], [59, -67.157, 0, -80.566, 2.76], [100, -67.969, 0.045, -45.827, 5.147], [17, -67.001, 7e-3, -44.294, 2.566], [12, -50.226, 0, -79.177, 5.823], [3, -78.96, 0, -43.482, 3.432], [17, -74.057, 0.082, -53.492, 5.063], [17, -72.443, 0.16, -62.339, 1.934], [0, -60.17, 0.303, -48.417, 1.619], [12, -51.833, 0.129, -52.307, 5.378], [12, -52.696, 0, -79.862, 3.35], [16, -67.509, 0.247, -66.726, 6.126], [16, -60.884, 0.95, -60.969, 2.337], [3, -65.568, 0, -77.048, 2.433], [17, -47.444, 0.016, -57.48, 1.198], [0, -65.613, 0.102, -46.181, 0.951], [16, -65.546, 0.297, -48.75, 1.231], [17, -67.323, 0, -76.874, 4.779], [16, -80.434, 0, -52.097, 2.581], [0, -79.584, 0, -76.62, 3.054], [16, -77.198, 6e-3, -54.744, 5.512], [0, -42.873, 0, -68.68, 2.421], [0, -60.762, 0, -75.236, 1.8], [0, -64.274, 0.842, -53.979, 4.315], [17, -69.827, 0, -80.385, 3.663], [3, -45.173, 0, -49.819, 1.521], [17, -52.406, 0.04, -49.04, 2.431], [16, -69.762, 0, -80.831, 0.739], [17, -48.12, 0.021, -61.993, 1.361], [0, -70.33, 0.412, -60.372, 5.146], [17, -61.913, 1.035, -60.013, 2.392], [16, -59.737, 0.069, -70.554, 3.15], [16, -77.814, 2e-3, -56.777, 6.222], [17, -60.964, 0, -80.921, 2.695], [16, -63.891, 0.859, -61.94, 3.047], [17, -76.791, 0, -45.124, 4.625], [17, -80.653, 0, -55.725, 3.067], [0, -68.286, 0, -77.18, 5.63], [0, -64.172, 0.516, -65.384, 2.633], [12, -80.646, 0, -78.77, 0.175], [3, -44.241, 0, -45.92, 0.462], [0, -42.018, 0, -77.364, 5.068], [16, -77.577, 0, -47.366, 5.251], [3, -79.289, 0, -60.199, 0.964], [12, -67.564, 0, -78.108, 2.633], [16, -54.721, 0.019, -45.821, 3.076], [12, -44.627, 0, -45.773, 2.178], [12, -78.185, 0, -79.892, 4.339], [17, -42.407, 0, -47.976, 1.567], [3, -65.279, 0.108, -46.283, 2.225], [17, -49.478, 0, -70.044, 4.579], [0, -77.013, 0, -76.636, 0.284], [17, -61.42, 0.504, -50.242, 3.831], [12, -73.018, 0, -44.558, 3.2], [0, -68.865, 0.337, -64.25, 0.421], [12, -68.525, 0.648, -57.795, 4.307], [16, -57.562, 0.816, -60.207, 1.614], [115, -64.767, 0, -78.339, 1.771], [115, -73.833, 0, -79.192, 2.262], [115, -61.142, 5e-3, -72.675, 3.831], [115, -79.543, 0, -70.648, 2.243], [115, -77.664, 0, -71.811, 3.928], [118, 71.611, 0, -47.161, 2.608], [118, 72.645, 0, -55.323, 2.756], [118, 52.264, 0.475, -65.568, 4.488], [118, 44.021, 0, -81.321, 0.02], [118, 73.376, 1.495, -69.203, 3.848], [118, 72.477, 1.198, -76.127, 0.945], [118, 74.285, 0, -61.479, 1.408], [118, 56.49, 0.308, -52.994, 5.64], [118, 65.334, 0.817, -66.889, 5.999], [118, 46.096, 0, -60.901, 0.489], [118, 80.356, 0, -56.438, 0.876], [118, 62.703, 0, -80.665, 3.238], [118, 62.95, 1.261, -58.558, 4.106], [118, 52.507, 0, -46.45, 0.377], [118, 80.937, 0, -48.809, 3.343], [118, 46.738, 0.891, -74.305, 1.22], [118, 63.098, 0.383, -53.517, 0.645], [118, 43.697, 0, -53.563, 1.488], [118, 55.113, 0.346, -76.473, 3.771], [118, 57.246, 1.303, -65.54, 6.192], [99, 50.989, 1.013, -71.605, 4.526], [101, 63.072, 0.119, -73.161, 6.14], [98, 66.656, 0.843, -61.859, 4.955], [98, 49.09, 0.795, -70.368, 0.601], [99, 61.557, 0, -75.599, 3.645], [98, 80.654, 0, -64.437, 3.499], [99, 69.234, 0, -50.114, 1.217], [100, 69.91, 0.313, -78.66, 0.132], [99, 44.122, 0, -47.658, 2.785], [100, 76.746, 0, -50.79, 3.49], [100, 49.904, 1.344, -74.392, 6.006], [100, 76.751, 0, -48.902, 3.645], [98, 55.159, 0.522, -69.339, 1.23], [98, 57.546, 0, -42.967, 4.191], [101, 56.586, 0, -80.764, 0.135], [99, 68.856, 0.82, -66.395, 0.231], [100, 60.086, 0.834, -55.264, 1.478], [99, 79.686, 0, -66.426, 2.975], [99, 55.427, 0, -43.384, 2.524], [96, 55.6, 0.024, -52, -1.571], [97, 50.2, 0, -48.882, -3.665], [96, 50.2, 5e-3, -55.117, -5.759], [27, 52.95, 0.025, -50.355, 4.456], [49, 50.1, 0, -52, 1.068], [19, 51.05, 0.072, -53.645, 5.208], [28, 52.95, 0.162, -53.646, 2.644], [12, 52, 1e-3, -52, 3.627], [12, 51.835, 1e-3, -51.849, 4.775], [12, 52.028, 0.017, -52.315, 6.038], [12, 52.236, 7e-3, -51.693, 1.383], [12, 51.56, 4e-3, -52.078, 0.03], [96, 71.6, 0, -52, -1.571], [97, 66.2, 0, -48.882, -3.665], [96, 66.2, 0.096, -55.117, -5.759], [49, 66.1, 0.052, -52, 2.453], [19, 67.05, 0.111, -53.645, 2.521], [28, 68.95, 0.021, -53.646, 0.031], [12, 68, 4e-3, -52, 2.717], [12, 67.835, 4e-3, -51.849, 1.466], [12, 68.028, 5e-3, -52.315, 4.364], [12, 68.236, 3e-3, -51.693, 3.68], [12, 67.56, 0.011, -52.078, 5.892], [96, 63.6, 0.738, -66, -1.571], [97, 58.2, 1.343, -62.882, -3.665], [96, 58.2, 0.32, -69.117, -5.759], [27, 60.95, 1.569, -64.355, 3.543], [49, 58.1, 1.272, -66, 4.412], [19, 59.05, 1.043, -67.645, 0.874], [28, 60.95, 1.038, -67.646, 2.039], [12, 60, 1.38, -66, 5.393], [12, 59.835, 1.415, -65.849, 0.66], [12, 60.028, 1.321, -66.315, 1.698], [12, 60.236, 1.427, -65.693, 3.114], [12, 59.56, 1.357, -66.078, 5.807], [96, 77.6, 0, -64, -1.571], [97, 72.2, 0, -60.882, -3.665], [96, 72.2, 0.288, -67.117, -5.759], [27, 74.95, 0, -62.355, 1.116], [49, 72.1, 0.205, -64, 5.828], [19, 73.05, 0.422, -65.645, 1.618], [28, 74.95, 0.274, -65.646, 4.806], [12, 74, 0.083, -64, 3.099], [12, 73.835, 0.079, -63.849, 4.351], [12, 74.028, 0.112, -64.315, 6.062], [12, 74.236, 0.049, -63.693, 4.735], [12, 73.56, 0.116, -64.078, 4.111], [96, 52.6, 0.274, -69, -1.571], [97, 47.2, 5e-3, -65.882, -3.665], [96, 47.2, 0.411, -72.117, -5.759], [27, 49.95, 0.2, -67.355, 0.637], [49, 47.1, 0.31, -69, 5.169], [19, 48.05, 0.73, -70.645, 3.433], [28, 49.95, 0.863, -70.646, 2.785], [12, 49, 0.485, -69, 4.257], [12, 48.835, 0.441, -68.849, 4.185], [12, 49.236, 0.422, -68.693, 3.643], [12, 48.56, 0.483, -69.078, 2.649], [5, 68.17, 0, -47.071, 0.142], [16, 80.349, 0.05, -71.229, 3.132], [16, 56.084, 1.304, -59.966, 0.854], [12, 46.624, 0, -53.728, 2.409], [5, 42.498, 0, -61.756, 3.036], [0, 49.366, 0.191, -80.233, 6.057], [12, 42.276, 0.017, -69.474, 0.445], [0, 77.129, 0, -43.143, 3.089], [12, 48.605, 0.102, -62.136, 4.211], [16, 42.463, 0, -45.441, 0.829], [0, 65.65, 0.28, -74.947, 3.339], [12, 46.829, 0, -52.652, 0.948], [16, 81.245, 0, -80.683, 1.568], [44, 68.556, 0, -45.874, 5.932], [5, 77.709, 0, -42.576, 5.795], [12, 60.649, 0.061, -74.117, 0.563], [16, 68.821, 2e-3, -51.765, 6.138], [12, 57.724, 0.141, -72.617, 0.647], [16, 78.917, 0.308, -71.269, 3.522], [12, 73.315, 0, -51.464, 1.712], [44, 53.669, 0.924, -62.576, 6.222], [0, 81.455, 0, -64.646, 5.11], [5, 61.689, 0.132, -51.222, 2.39], [44, 68.867, 0.979, -67.816, 3.469], [16, 68.879, 0.844, -75.918, 3.617], [44, 59.658, 3e-3, -48.51, 4.451], [5, 61.061, 1.457, -65.294, 0.83], [5, 78.404, 0, -80.677, 0.867], [44, 68.993, 0, -45.383, 4.19], [5, 68.187, 0, -46.026, 1.655], [12, 58.855, 0, -45.101, 3.715], [0, 49.238, 0, -51.664, 5.407], [0, 71.043, 1.92, -71.405, 2.86], [0, 59.222, 1.619, -59.704, 4.805], [44, 43.021, 0.048, -76.531, 3.602], [44, 55.845, 0.885, -56.991, 3.906], [16, 56.031, 0.07, -79.684, 3.814], [5, 61.629, 1e-3, -48.754, 0.92], [44, 76.754, 0.612, -69.09, 3.115], [44, 66.881, 0, -80.439, 2.218], [5, 58.727, 0, -46.88, 1.186], [5, 81.694, 0, -54.281, 3.479], [0, 60.585, 0, -44.596, 4.675], [16, 50.609, 0.202, -57.501, 6.066], [16, 52.34, 0.231, -55.354, 3.686], [16, 47.48, 0.494, -69.826, 4.648], [5, 42.301, 0, -56.913, 2.254], [16, 51.437, 0.485, -62.37, 2.825], [5, 57.224, 1.28, -58.385, 6.067], [12, 53.287, 0.802, -63.225, 2.183], [0, 80.298, 0, -65.593, 2.387], [44, 69.684, 1.698, -70.944, 5.976], [16, 56.95, 1.346, -59.081, 5.091], [16, 62.063, 0.218, -72.022, 3.131], [0, 55.234, 0.696, -67.655, 2.221], [12, 70.783, 1.84, -73.403, 0.324], [5, 48.489, 0, -54.451, 4.595], [16, 62.288, 0, -76.92, 4.674], [16, 59.109, 0.083, -50.33, 1.029], [16, 58.394, 0.014, -76.352, 5.463], [0, 67.06, 0.977, -71.723, 1.671], [44, 78.796, 0, -60.035, 2.846], [16, 81.04, 0, -76.868, 1.595], [0, 79.476, 0.192, -70.113, 3.167], [44, 59.399, 1e-3, -47.38, 5.391], [5, 42.856, 0, -46.461, 4.552], [5, 71.013, 1.934, -71.681, 5.895], [44, 59.721, 1.215, -66.914, 0.222], [16, 67.798, 0, -47.541, 0.753], [16, 59.756, 0.397, -52.931, 1.064], [0, 64.272, 0, -46.049, 2.04], [44, 45.132, 0.146, -68.393, 0.011], [12, 81.481, 0, -58.652, 2.269], [16, 64.422, 1.215, -63.884, 0.052], [16, 79.191, 0.254, -70.384, 1.546], [16, 42.819, 0, -42.271, 0.318], [5, 68.002, 0.847, -75.115, 2.099], [16, 59.523, 2e-3, -48.089, 4.216], [44, 43.851, 0, -57.124, 2.897], [58, 45.371, 0, -63.571, 4.098], [58, 77.142, 0.822, -73.041, 3.942], [58, 50.051, 0, -44.257, 5.005], [58, 42.041, 0.039, -73.195, 3.917], [58, 74.958, 0, -52.631, 3.111], [93, 79, 0, -45, 4.975], [93, 80, 0, -50, 0.3], [173, 54.761, 0.516, -72.44, 0.478, -1, [1, 42, 82, -82, -42, 1.857, 5.201, 1.538]], [166, 62.942, 0, -48.75, 2.888, -1, [1, 42, 82, -82, -42, 1.133, 4.514, 1.338]], [172, 49.167, 0.096, -64.582, 3.077, -1, [1, 42, 82, -82, -42, 1.808, 3.508, 1.294]], [174, 45.635, 0, -47.806, 3.509, -1, [1, 42, 82, -82, -42, 1.83, 1.676, 1.616]], [173, 55.011, 0, -46.081, 2.143, -1, [1, 42, 82, -82, -42, 2.393, 1.804, 1.555]], [177, 56.635, 1.41, -60.24, 0.057, -1, [1, 42, 82, -82, -42, 1.152, 0.925, 1.16]], [172, 44.115, 0.169, -76.154, 1.723, -1, [1, 42, 82, -82, -42, 2.054, 2.619, 1.606]], [12, 58.339, 0.325, -71.227, 3.188], [12, 58.888, 0.232, -71.94, 6.192], [12, 59.537, 0.154, -72.563, 3.137], [12, 60.272, 0.109, -73.083, 3.671], [12, 61.077, 0.085, -73.486, 2.956], [12, 61.932, 0.066, -73.765, 5.878], [12, 62.82, 0.071, -73.913, 4.736], [12, 49.759, 0, -46.176, 5.457], [12, 54.907, 0, -47.067, 1.987], [12, 55.751, 0, -46.755, 2.65], [12, 56.539, 0, -46.321, 4.851], [12, 52.607, 1.05, -73.127, 5.651], [12, 52.989, 0.943, -73.942, 0.305], [12, 58.175, 0.01, -76.999, 4.616], [12, 67.43, 0.663, -65.635, 4.792], [12, 67.376, 0.638, -64.737, 4.026], [12, 67.189, 0.705, -63.856, 5.597], [12, 66.872, 0.798, -63.014, 4.238], [12, 65.23, 1.113, -60.896, 5.771], [87, -45.114, 0, 46.548, 3.597], [31, -43.814, 0, 47.048, 1.937], [36, -46.314, 0, 47.548, 5.479], [22, -43.214, 0, 46.548, 4.257], [19, -44.526, 0, 48.355, 0.291], [23, -46.651, 0, 47.665, 2.304], [13, -46.651, 0, 45.431, 1.055], [5, -44.527, 0, 44.741, 5.94], [86, -53.122, 0, 46.75, 5.6], [31, -51.822, 0, 47.25, 0.988], [36, -54.322, 0, 47.75, 1.425], [22, -51.222, 0, 46.75, 1.432], [19, -52.534, 0, 48.557, 4.283], [23, -54.659, 0, 47.867, 4.995], [13, -54.659, 0, 45.633, 6.235], [5, -52.535, 0, 44.943, 0.145], [87, -60.665, 0, 46.125, 2.41], [31, -59.365, 0, 46.625, 4.408], [36, -61.865, 0, 47.125, 4.476], [22, -58.765, 0, 46.125, 2.968], [19, -60.078, 0, 47.932, 0.554], [23, -62.202, 0, 47.242, 4.358], [13, -62.203, 0, 45.009, 2.184], [5, -60.079, 0, 44.318, 2.424], [86, -69.443, 0, 47.409, 2.555], [31, -68.143, 0, 47.909, 5.615], [36, -70.643, 0, 48.409, 2.532], [22, -67.543, 0, 47.409, 4.002], [19, -68.856, 0, 49.216, 5.599], [23, -70.98, 0, 48.526, 4.03], [13, -70.981, 0, 46.293, 2.314], [5, -68.856, 0, 45.602, 2.031], [87, -77.192, 0, 47.065, 5.056], [31, -75.892, 0, 47.565, 2.801], [36, -78.392, 0, 48.065, 6.27], [22, -75.292, 0, 47.065, 2.025], [19, -76.605, 0, 48.872, 3.199], [23, -78.729, 0, 48.182, 5.656], [13, -78.729, 0, 45.948, 4.275], [5, -76.605, 0, 45.258, 2.023], [86, -45.679, 0, 57.851, 2.244], [31, -44.379, 0, 58.351, 0.402], [36, -46.879, 0, 58.851, 5.759], [22, -43.779, 0, 57.851, 0.187], [19, -45.092, 0, 59.658, 2.733], [23, -47.216, 0, 58.968, 1.878], [13, -47.216, 0, 56.734, 0.052], [5, -45.092, 0, 56.044, 2.416], [87, -53.68, 0, 57.652, 1.101], [31, -52.38, 0, 58.152, 2.33], [36, -54.88, 0, 58.652, 3.38], [22, -51.78, 0, 57.652, 5.907], [19, -53.093, 0, 59.459, 0.786], [23, -55.217, 0, 58.769, 2.059], [13, -55.217, 0, 56.536, 1.531], [5, -53.093, 0, 55.845, 4.2], [86, -61.155, 0, 57.488, 3.005], [31, -59.855, 0, 57.988, 0.046], [36, -62.355, 0, 58.488, 0.242], [22, -59.255, 0, 57.488, 1.872], [19, -60.567, 0, 59.295, 5.271], [23, -62.692, 0, 58.605, 1.98], [13, -62.692, 0, 56.372, 3.782], [5, -60.568, 0, 55.681, 4.354], [87, -68.225, 0, 58.037, 5.19], [31, -66.925, 0, 58.537, 1.821], [36, -69.425, 0, 59.037, 0.614], [22, -66.325, 0, 58.037, 1.516], [19, -67.638, 0, 59.844, 2.392], [23, -69.762, 0, 59.154, 6.035], [13, -69.762, 0, 56.921, 2.076], [5, -67.638, 0, 56.23, 4.819], [86, -75.962, 0, 57.699, 1.286], [31, -74.662, 0, 58.199, 2.819], [36, -77.162, 0, 58.699, 3.205], [22, -74.062, 0, 57.699, 2.13], [19, -75.375, 0, 59.506, 0.529], [23, -77.499, 0, 58.816, 1.277], [13, -77.499, 0, 56.582, 5.13], [5, -75.375, 0, 55.892, 5.643], [87, -45.163, 0, 69.303, 0.935], [31, -43.863, 0, 69.803, 2.795], [36, -46.363, 0, 70.303, 6.074], [22, -43.263, 0, 69.303, 5.684], [19, -44.576, 0, 71.11, 0.985], [23, -46.7, 0, 70.42, 1.674], [13, -46.7, 0, 68.187, 5.104], [5, -44.576, 0, 67.496, 1.35], [86, -54.425, 0, 69.694, 5.655], [31, -53.125, 0, 70.194, 2.571], [36, -55.625, 0, 70.694, 0.42], [22, -52.525, 0, 69.694, 2.815], [19, -53.838, 0, 71.501, 1.552], [23, -55.962, 0, 70.811, 2.32], [13, -55.963, 0, 68.577, 4.132], [5, -53.838, 0, 67.887, 0.135], [87, -62.108, 0, 69.075, 3.877], [31, -60.808, 0, 69.575, 3.484], [36, -63.308, 0, 70.075, 5.473], [22, -60.208, 0, 69.075, 1.632], [19, -61.521, 0, 70.882, 6.099], [23, -63.645, 0, 70.192, 5.058], [13, -63.645, 0, 67.959, 6.146], [5, -61.521, 0, 67.268, 2.654], [86, -68.837, 0, 69.801, 2.026], [31, -67.537, 0, 70.301, 5.564], [36, -70.037, 0, 70.801, 1.933], [22, -66.937, 0, 69.801, 1.327], [19, -68.25, 0, 71.608, 3.5], [23, -70.374, 0, 70.918, 1.881], [13, -70.374, 0, 68.684, 0.387], [5, -68.25, 0, 67.994, 2.932], [119, -43.178, 0, 53.319, 0.732], [119, -75.249, 0, 74.637, 3.636], [119, -75.621, 0, 65.431, 3.45], [119, -81.927, 0, 72.411, 3.345], [119, -81.327, 0, 51.602, 4.089], [119, -62.113, 0, 52.687, 0.41], [119, -72.349, 0, 51.778, 4.559], [119, -60.041, 0, 77.041, 5.028], [119, -79.245, 0, 79.128, 2.806], [119, -65.221, 0, 79.795, 3.918], [119, -63.11, 0, 42.043, 1.27], [119, -50.838, 0, 62.017, 2.256], [92, -79, 0, 70, 0.4], [92, -76, 0, 76, 0.8], [93, -70, 0, 79, 1.3], [140, -80, 0, 54, 0.1], [139, -50, 0, 79, 1.5], [92, -63, 0, 80, 1.2], [23, -67.952, 0, 78.154, 1.119], [9, -62.952, 0, 64.489, 6.041], [22, -47.779, 0, 56.831, 4.692], [19, -51.709, 0, 75.074, 1.248], [22, -70.926, 0, 74.811, 5.598], [5, -56.663, 0, 49.61, 5.633], [19, -78.419, 0, 61.694, 0.096], [9, -60.151, 0, 70.576, 4.745], [5, -44.303, 0, 47.564, 2.07], [4, -50.618, 0, 66.906, 4.653], [22, -57.671, 0, 49.451, 3.843], [22, -65.006, 0, 47.357, 2.491], [4, -67.868, 0, 60.134, 3.485], [9, -81.068, 0, 45.173, 3.775], [5, -44.466, 0, 62.903, 0.843], [5, -62.897, 0, 67.81, 0.5], [18, -60.318, 0, 62.93, 0.018], [18, -59.967, 0, 80.44, 4.022], [18, -44.005, 0, 56.982, 4.678], [4, -56.283, 0, 48.009, 4.945], [23, -45.707, 0, 79.083, 0.159], [4, -58.928, 0, 70.895, 4.53], [13, -66.061, 0, 70.837, 5.699], [13, -57.92, 0, 65.75, 0.055], [9, -60.35, 0, 63.928, 5.828], [22, -50.396, 0, 66.007, 3.473], [22, -76.022, 0, 52.309, 1.705], [9, -69.288, 0, 77.235, 6.106], [22, -51.846, 0, 58.642, 3.249], [18, -55.836, 0, 51.75, 3.012], [23, -74.13, 0, 61.245, 3.545], [18, -55.294, 0, 78.36, 2.629], [18, -54.53, 0, 70.943, 0.228], [19, -63.9, 0, 73.083, 1.992], [9, -68.769, 0, 81.857, 1.072], [23, -55.522, 0, 75.947, 0.473], [22, -71.318, 0, 43.883, 0.539], [9, -54.233, 0, 43.063, 0.818], [18, -72.795, 0, 81.997, 0.995], [9, -51.133, 0, 49.993, 3.356], [19, -42.798, 0, 76.224, 0.056], [18, -69.886, 0, 53.332, 5.72], [19, -69.886, 0, 57.928, 5.452], [18, -75.833, 0, 71.251, 3.499], [19, -56.027, 0, 43.78, 5.592], [13, -45.091, 0, 42.475, 1.572], [9, -71.632, 0, 81.209, 1.955], [23, -72.109, 0, 48.215, 1.747], [18, -61.692, 0, 59.082, 3.576], [22, -49.678, 0, 42.874, 3.577], [9, -58.088, 0, 54.969, 2.417], [5, -51.904, 0, 70.939, 1.769], [13, -78.607, 0, 73.107, 0.854], [13, -79.827, 0, 49.157, 5.77], [13, -57.375, 0, 50.211, 3.835], [4, -76.445, 0, 52.679, 5.502], [4, -46.549, 0, 75.2, 0.01], [19, -67.477, 0, 42.948, 2.737], [22, -45.444, 0, 66.328, 1.591], [18, -54.294, 0, 73.648, 4.195], [9, -50.148, 0, 72.57, 6.131], [13, -54.407, 0, 53.616, 0.386], [9, -48.767, 0, 56.628, 4.633], [19, -54.522, 0, 81.038, 0.813], [19, -52.039, 0, 72.348, 1.248], [18, -46.377, 0, 63.592, 0.945], [22, -62.034, 0, 63.538, 2.777], [13, -45.39, 0, 75.067, 2.186], [19, -52.352, 0, 75.461, 2.861], [4, -52.644, 0, 49.186, 2.508], [18, -55.372, 0, 80.619, 0.885], [23, -53.435, 0, 64.778, 4.548], [13, -80.808, 0, 58.561, 3.276], [19, -50.795, 0, 53.986, 5.135], [5, -51.412, 0, 51.724, 4.024], [23, -42.186, 0, 66.574, 6e-3], [23, -59.489, 0, 69.304, 0.965], [5, -77.524, 0, 55.498, 4.488], [19, -78.328, 0, 46.374, 2.155], [19, -46.856, 0, 74.773, 1.975], [168, -46.168, 0, 55.399, 2.669, -1, [1, -82, -42, 42, 82, 1.725, 4.224, 1.452]], [169, -67.948, 0, 46.447, 1.519, -1, [1, -82, -42, 42, 82, 1.73, 3.497, 1.145]], [177, -47.133, 0, 53.811, 1.274, -1, [1, -82, -42, 42, 82, 2.233, 2.992, 1.451]], [166, -59.867, 0, 75.698, 1.931, -1, [1, -82, -42, 42, 82, 0.123, 0.695, 1.102]], [172, -51.145, 0, 73.893, 6.031, -1, [1, -82, -42, 42, 82, 0.591, 0.733, 1.235]], [169, -61.503, 0, 57.721, 3.858, -1, [1, -82, -42, 42, 82, 0.727, 5.004, 1.222]], [173, -76.405, 0, 58.887, 5.771, -1, [1, -82, -42, 42, 82, 2.896, 2.437, 1.669]], [168, -72.897, 0, 64.278, 1.183, -1, [1, -82, -42, 42, 82, 2.418, 2.724, 1.198]], [176, -47.729, 0, 48.677, 5.956, -1, [1, -82, -42, 42, 82, 0.383, 0.536, 1.265]], [170, -67.968, 0, 67.397, 3.905, -1, [1, -82, -42, 42, 82, 1.509, 0.817, 1.6]], [175, -50.517, 0, 50.498, 1.265, -1, [1, -82, -42, 42, 82, 0.976, 1.388, 1.559]], [168, -52.549, 0, 64.96, 1.278, -1, [1, -82, -42, 42, 82, 2.096, 0.343, 1.495]], [166, -52.546, 0, 58.245, 4.221, -1, [1, -82, -42, 42, 82, 0.51, 3.266, 1.236]], [172, -64.301, 0, 47.968, 0.731, -1, [1, -82, -42, 42, 82, 2.641, 2.407, 1.478]], [61, -45.823, 0, 72.457, 5.964], [33, -63.331, 0, 55.414, 5.207], [61, -57.708, 0, 64.601, 5.456], [61, -80.764, 0, 45.022, 3.19], [33, -55.894, 0, 69.819, 1.857], [65, -53.909, 0, 50.754, 3.531], [58, -47.203, 0, 73.487, 5.904], [33, -51.824, 0, 53.8, 3.437], [65, -70.774, 0, 61.81, 1.151], [58, -57.866, 0, 56.985, 6.107], [61, -61.011, 0, 48.315, 0.174], [136, 48, 0, 56, 1.571], [137, 57.4, 0, 56, 0], [47, 58.038, 2.424, 56.349, 3.439, 2092], [39, 56.762, 2.424, 55.651, 4.348, 2092], [138, 66.8, 0, 56, 1.571], [136, 76.2, 0, 56, 0], [137, 48, 0, 65.5, 1.571], [138, 57.4, 0, 65.5, 0], [136, 66.8, 0, 65.5, 1.571], [47, 67.149, 2.424, 64.862, 4.237, 2099], [39, 66.451, 2.424, 66.138, 3.253, 2099], [137, 76.2, 0, 65.5, 0], [138, 48, 0, 75, 1.571], [136, 57.4, 0, 75, 0], [137, 66.8, 0, 75, 1.571], [138, 76.2, 0, 75, 0], [47, 76.838, 2.424, 75.349, 0.341, 2106], [39, 75.562, 2.424, 74.651, 2.876, 2106], [144, 44, 0, 48, 3.185], [144, 80, 0, 48, 2], [131, 60, 0, 46, 1.57], [130, 72, 0, 46, 1.57], [132, 45, 0, 80, 1.57], [128, 55, 0, 81, 1.57], [133, 66, 0, 81, 1.57], [64, 44, 0, 68, 4.815], [64, 44, 0, 69.25, 3.688], [64, 44, 0, 70.5, 5.342], [64, 45.25, 0, 68, 0.82], [64, 45.25, 0, 69.25, 5.168], [64, 45.25, 0, 70.5, 0.22], [64, 46.5, 0, 68, 0.032], [64, 46.5, 0, 69.25, 5.955], [64, 46.5, 0, 70.5, 6.261], [64, 47.75, 0, 68, 4.946], [64, 47.75, 0, 69.25, 0.985], [64, 47.75, 0, 70.5, 5.129], [64, 49, 0, 68, 5.185], [64, 49, 0, 69.25, 0.907], [64, 49, 0, 70.5, 4.792], [48, 72, 0, 70, 3.722], [48, 72, 0, 70.95, 2.334], [48, 72, 0, 71.9, 5.209], [48, 72, 0, 72.85, 1.26], [48, 72.95, 0, 70, 2.509], [48, 72.95, 0, 70.95, 2.881], [48, 72.95, 0, 71.9, 4.804], [48, 72.95, 0, 72.85, 5.246], [48, 73.9, 0, 70, 3.691], [48, 73.9, 0, 70.95, 5.562], [48, 73.9, 0, 71.9, 3.409], [48, 73.9, 0, 72.85, 1.006], [48, 74.85, 0, 70, 3.934], [48, 74.85, 0, 70.95, 5.865], [59, 43.6, 0, 55.188, 3.759], [62, 50.527, 0, 71.96, 0.108], [47, 45.352, 0, 72.953, 5.142], [48, 56.132, 0, 70.083, 3.977], [47, 61.526, 0, 54.606, 3.196], [48, 51.556, 0, 76.331, 3.332], [62, 73.03, 0, 79.395, 0.794], [59, 44.738, 0, 81.983, 2.618], [64, 44.055, 0, 76.736, 6.215], [59, 72.663, 0, 61.218, 0.431], [48, 69.688, 0, 78.476, 0.092], [64, 63.12, 0, 47.692, 0.808], [48, 60.777, 0, 48.302, 1.206], [62, 55.483, 0, 52.064, 5.563], [62, 60.13, 0, 79.016, 2.721], [62, 71.295, 0, 52.72, 3.368], [62, 68.839, 0, 57.631, 3.731], [59, 51.605, 0, 62.749, 3.364], [59, 54.607, 0, 60.621, 2.98], [59, 49.564, 0, 78.994, 3.847], [47, 54.03, 0, 70.613, 1.957], [47, 78.761, 0, 56.194, 5.752], [62, 59.567, 0, 57.762, 4.958], [64, 79.256, 0, 52.669, 4.806], [48, 62.705, 0, 49.554, 4.346], [47, 48.555, 0, 79.483, 2.894], [62, 48.582, 0, 46.895, 3.254], [62, 47.796, 0, 46.638, 0.417], [62, 73.787, 0, 49.354, 0.595], [48, 76.809, 0, 50.25, 0.632], [59, 69.858, 0, 49.643, 5.975], [62, 59.533, 0, 80.637, 5.152], [62, 64.56, 0, 69.378, 2.248], [48, 48.103, 0, 52.094, 5.107], [62, 59.727, 0, 71.57, 5e-3], [64, 59.984, 0, 67.528, 3.743], [48, 70.95, 0, 77.577, 0.81], [62, 77.325, 0, 71.159, 5.694], [59, 73.676, 0, 76.272, 2.137], [62, 64.409, 0, 45.782, 5.655], [62, 71.219, 0, 55.877, 1.732], [64, 43.958, 0, 53.88, 5.245], [62, 47.68, 0, 81.279, 4.794], [62, 42.937, 0, 59.256, 3.154], [64, 42.073, 0, 52.889, 6.192], [62, 78.728, 0, 76.501, 4.755], [47, 53.654, 0, 43.533, 2.516], [59, 42.188, 0, 44.576, 4.84], [64, 66.109, 0, 46.036, 2.197], [62, 47.497, 0, 51.617, 6.238], [64, 80.782, 0, 67.189, 5.003], [62, 75.003, 0, 59.407, 0.871], [48, 63.7, 0, 58.943, 2.769], [62, 76.607, 0, 43.484, 4.531], [64, 73.437, 0, 81.486, 0.055], [64, 65.515, 0, 61.468, 2.193], [59, 67.947, 0, 70.221, 4.579], [62, 65.424, 0, 47.168, 4.272], [62, 73.389, 0, 47.878, 4.491], [47, 63.754, 0, 48.351, 2.377], [11, 75.814, 0, 44.309, 5.952], [6, 48.581, 0, 81.103, 3.52], [6, 62.034, 0, 59.69, 0.804], [8, 78.272, 0, 44.868, 5.104], [11, 65.47, 0, 54.235, 4.325], [6, 54.092, 0, 52.662, 1.439], [19, 71.219, 0, 71.795, 3.56], [5, 77.033, 0, 49.36, 1.648], [5, 55.861, 0, 44.296, 0.183], [8, 78.485, 0, 62.164, 4.313], [5, 42.291, 0, 45.13, 0.706], [6, 68.92, 0, 69.706, 4.524], [5, 76.617, 0, 60.385, 4.701], [19, 72.252, 0, 51.655, 5.725], [6, 72.678, 0, 65.865, 4.796], [8, 69.17, 0, 61.632, 3.884], [11, 61.671, 0, 69.032, 1.261], [8, 47.378, 0, 81.604, 0.113], [5, 77.477, 0, 48.884, 0.583], [6, 64.906, 0, 52.491, 2.896], [6, 49.377, 0, 69.928, 1.284], [8, 70.17, 0, 74.169, 3.385], [19, 68.885, 0, 52.157, 1.351], [19, 47.411, 0, 72.847, 5.707], [6, 43.004, 0, 76.903, 0.033], [19, 72.124, 0, 75.763, 2.577], [19, 78.925, 0, 51.385, 3.72], [5, 72.664, 0, 80.883, 0.566], [11, 70.066, 0, 62.807, 4.285], [8, 50.864, 0, 68.662, 5.327], [11, 75.465, 0, 79.846, 5.398], [8, 65.443, 0, 72.136, 2.75], [11, 53.074, 0, 50.104, 4.358], [5, 46.435, 0, 52.202, 3.642], [19, 43.805, 0, 77.305, 6.074], [6, 45.979, 0, 69.85, 3.128], [11, 43.587, 0, 65.335, 5.496], [94, 62.704, 0, 79.182, 0.643], [94, 70.449, 0, 60.036, 1.741], [94, 56.486, 0, 48.55, 2.684], [167, 52.33, 0, 61.959, 0.016, -1, [1, 41, 82, 42, 82, 1.686, 4.989, 1.645]], [167, 66.593, 0, 62.032, 4.122, -1, [1, 41, 82, 42, 82, 0.741, 1.239, 1.522]], [167, 44.431, 0, 46.873, 2.954, -1, [1, 41, 82, 42, 82, 1.367, 5.291, 1.69]], [167, 78.973, 0, 46.816, 1.845, -1, [1, 41, 82, 42, 82, 2.293, 4.889, 1.324]], [167, 74.308, 0, 55.703, 2.445, -1, [1, 41, 82, 42, 82, 0.795, 4.181, 1.573]], [167, 63.508, 0, 59.933, 4.64, -1, [1, 41, 82, 42, 82, 0.89, 5.751, 1.259]], [160, -6, 0, 41.5, 1.571], [161, 88, 0, -40, 0], [161, -88, 0, 44, 3.142], [160, 60, 0, -41.5, -1.571], [132, -38.9, 0, -76, 0], [126, -38.9, 0, -67.4, 0], [129, -38.9, 0, -58.8, 0], [120, -38.9, 0, -7.2, 0], [121, -38.9, 0, 44.4, 0], [123, -38.9, 0, 61.6, 0], [124, -38.9, 0, 70.2, 0], [112, -30.7, 0, -78, -1.571], [95, -41.4, 0, -74, 2.831], [63, -30.5, 0, -71, 1.795], [112, -30.7, 0, -64, -1.571], [95, -41.4, 0, -60, 3.395], [51, -30.5, 0, -57, 5.636], [112, -30.7, 0, -50, -1.571], [60, -41.4, 0, -46, 3.74], [54, -30.5, 0, -43, 1.836], [112, -30.7, 0, -22, -1.571], [95, -41.4, 0, -18, 5.151], [57, -30.5, 0, -15, 0.125], [112, -30.7, 0, -8, -1.571], [112, -30.7, 0, 6, -1.571], [115, -41.4, 0, 10, 5.688], [51, -30.5, 0, 13, 1.288], [112, -30.7, 0, 20, -1.571], [95, -41.4, 0, 24, 5.458], [60, -30.5, 0, 27, 5.536], [112, -30.7, 0, 48, -1.571], [51, -30.5, 0, 55, 4.44], [112, -30.7, 0, 62, -1.571], [51, -41.4, 0, 66, 1.897], [54, -30.5, 0, 69, 3.615], [112, -30.7, 0, 76, -1.571], [60, -41.4, 0, 80, 0.483], [114, -30.5, 0, 83, 3.039], [123, -76, 0, -38.9, 1.571], [123, 44.4, 0, -38.9, 1.571], [51, -71, 0, -30.5, 1.62], [54, -57, 0, -30.5, 5.299], [60, -43, 0, -30.5, 4.398], [112, -22, 0, -30.7, 3.142], [76, -18, 0, -41.4, 2.28], [51, -15, 0, -30.5, 0.85], [112, -8, 0, -30.7, 3.142], [112, 6, 0, -30.7, 3.142], [51, 10, 0, -41.4, 0.686], [51, 13, 0, -30.5, 4.054], [112, 20, 0, -30.7, 3.142], [95, 24, 0, -41.4, 3.594], [63, 27, 0, -30.5, 3.166], [112, 48, 0, -30.7, 3.142], [95, 52, 0, -41.4, 5.131], [115, 66, 0, -41.4, 2.427], [54, 69, 0, -30.5, 0.607], [54, 80, 0, -41.4, 4.541], [60, 83, 0, -30.5, 4.198], [125, 38.9, 0, 1.4, 0], [120, 38.9, 0, 10, 0], [123, 38.9, 0, 44.4, 0], [122, 38.9, 0, 53, 0], [120, 38.9, 0, 70.2, 0], [112, 30.7, 0, -78, 1.571], [114, 30.5, 0, -71, 5.017], [112, 30.7, 0, -64, 1.571], [54, 41.4, 0, -60, 5.895], [63, 30.5, 0, -57, 2.252], [112, 30.7, 0, -50, 1.571], [57, 41.4, 0, -46, 3.113], [54, 30.5, 0, -43, 3.329], [112, 30.7, 0, -22, 1.571], [114, 30.5, 0, -15, 1.402], [112, 30.7, 0, -8, 1.571], [60, 41.4, 0, -4, 5.176], [112, 30.7, 0, 6, 1.571], [51, 41.4, 0, 10, 2.265], [54, 30.5, 0, 13, 1.381], [112, 30.7, 0, 20, 1.571], [51, 41.4, 0, 24, 0.842], [63, 30.5, 0, 27, 0.642], [112, 30.7, 0, 48, 1.571], [57, 41.4, 0, 52, 5.666], [54, 30.5, 0, 55, 0.835], [112, 30.7, 0, 62, 1.571], [57, 41.4, 0, 66, 3.372], [57, 30.5, 0, 69, 5.807], [112, 30.7, 0, 76, 1.571], [57, 41.4, 0, 80, 0.521], [57, 30.5, 0, 83, 4.157], [127, -76, 0, 38.9, 1.571], [122, -67.4, 0, 38.9, 1.571], [125, -58.8, 0, 38.9, 1.571], [120, 18.6, 0, 38.9, 1.571], [129, 44.4, 0, 38.9, 1.571], [126, 70.2, 0, 38.9, 1.571], [112, -78, 0, 30.7, 0], [95, -74, 0, 41.4, 1.362], [112, -64, 0, 30.7, 0], [63, -57, 0, 30.5, 1.033], [112, -50, 0, 30.7, 0], [57, -46, 0, 41.4, 1.963], [63, -43, 0, 30.5, 0.53], [112, -22, 0, 30.7, 0], [57, -18, 0, 41.4, 0.805], [63, -15, 0, 30.5, 3.558], [112, -8, 0, 30.7, 0], [112, 6, 0, 30.7, 0], [54, 13, 0, 30.5, 5.687], [112, 20, 0, 30.7, 0], [57, 24, 0, 41.4, 0.976], [114, 27, 0, 30.5, 0.817], [112, 48, 0, 30.7, 0], [51, 52, 0, 41.4, 3.209], [60, 55, 0, 30.5, 3.388], [57, 66, 0, 41.4, 0.035], [51, 69, 0, 30.5, 3.202], [112, 76, 0, 30.7, 0], [115, 80, 0, 41.4, 0.902], [60, 83, 0, 30.5, 3.44], [111, -41.3, 0, -41.3, 3.142], [111, -30.7, 0, -30.7, 0], [111, -41.3, 0, 41.3, 3.142], [111, -30.7, 0, 30.7, 0], [111, 30.7, 0, -30.7, 3.142], [111, 41.3, 0, -41.3, 0], [111, 30.7, 0, 30.7, 3.142], [111, 41.3, 0, 41.3, 0], [18, 36.004, 0, -59.034, 1.678], [18, 36.004, 0, -57.734, 2.582], [18, 36.004, 0, -56.434, 2.465], [18, 36.004, 0, -55.134, 4.085], [18, 36.004, 0, -53.834, 0.26], [18, 36.004, 0, -52.534, 4.294], [4, -56.419, 0, -36.384, 2.717], [4, -55.119, 0, -36.384, 5.76], [4, -53.819, 0, -36.384, 2.299], [4, -52.519, 0, -36.384, 0.517], [4, -51.219, 0, -36.384, 0.066], [4, -49.919, 0, -36.384, 3.818], [18, 4.426, 0, -36.413, 6.054], [18, 5.726, 0, -36.413, 1.559], [18, 7.026, 0, -36.413, 5.703], [18, 8.326, 0, -36.413, 3.305], [18, 9.626, 0, -36.413, 1.445], [18, 10.926, 0, -36.413, 2.742], [18, 36.265, 0, 27.716, 1.873], [18, 36.265, 0, 29.016, 1.778], [18, 36.265, 0, 30.316, 4.971], [18, 36.265, 0, 31.616, 2e-3], [18, 36.265, 0, 32.916, 6.056], [18, 36.265, 0, 34.216, 6.157], [5, 35.745, 0, -13.129, 0.543], [5, 35.745, 0, -11.829, 2.592], [5, 35.745, 0, -10.529, 2.31], [5, 35.745, 0, -9.229, 5.686], [5, 35.745, 0, -7.929, 0.446], [5, 35.745, 0, -6.629, 1.883], [8, -35.88, 0, -32.306, 5.788], [8, -35.88, 0, -31.006, 2.121], [8, -35.88, 0, -29.706, 0.263], [8, -35.88, 0, -28.406, 1.014], [8, -35.88, 0, -27.106, 3.378], [8, -35.88, 0, -25.806, 6.037], [18, 8.416, 0, -36.813, 4.034], [18, 9.716, 0, -36.813, 2.776], [18, 11.016, 0, -36.813, 1.142], [18, 12.316, 0, -36.813, 2.843], [18, 13.616, 0, -36.813, 5.082], [18, 14.916, 0, -36.813, 4.966], [5, 36.608, 0, -34.21, 6.095], [5, 36.608, 0, -32.91, 5.16], [5, 36.608, 0, -31.61, 2.639], [5, 36.608, 0, -30.31, 2.375], [47, 35.221, 0, 7.042, 0.969], [47, 35.221, 0, 8.342, 6.071], [47, 35.221, 0, 9.642, 3.999], [47, 35.221, 0, 10.942, 4.356], [47, 35.221, 0, 12.242, 1.599], [47, 35.221, 0, 13.542, 2.742], [18, 36.694, 0, -10.449, 5.785], [18, 36.694, 0, -9.149, 0.342], [18, 36.694, 0, -7.849, 4.801], [18, 36.694, 0, -6.549, 5.106], [18, 36.694, 0, -5.249, 2.73], [18, 36.694, 0, -3.949, 5.439], [47, 49.36, 0, -35.315, 2.384], [47, 50.66, 0, -35.315, 4.374], [47, 51.96, 0, -35.315, 3.376], [47, 53.26, 0, -35.315, 5.218], [47, 54.56, 0, -35.315, 1.099], [47, 55.86, 0, -35.315, 0.479], [47, 29.864, 0, 36.916, 2.51], [47, 31.164, 0, 36.916, 4.681], [47, 32.464, 0, 36.916, 2.044], [47, 33.764, 0, 36.916, 2.344], [47, 35.064, 0, 36.916, 5.116], [47, 36.364, 0, 36.916, 0.814], [18, 35.203, 0, -0.808, 0.291], [18, 35.203, 0, 0.492, 1.646], [18, 35.203, 0, 1.792, 1.784], [18, 35.203, 0, 3.092, 2.458], [18, 35.203, 0, 4.392, 2.619], [18, 35.203, 0, 5.692, 3.29], [8, -48.827, 0, -36.096, 1.098], [8, -47.527, 0, -36.096, 0.559], [8, -46.227, 0, -36.096, 4.501], [8, -44.927, 0, -36.096, 0.16], [8, -43.627, 0, -36.096, 5.964], [8, -42.327, 0, -36.096, 0.171], [4, 36.496, 0, 18.355, 5.759], [4, 36.496, 0, 19.655, 3.486], [4, 36.496, 0, 20.955, 3.154], [4, 36.496, 0, 22.255, 5.109], [4, 36.496, 0, 23.555, 4.998], [4, 36.496, 0, 24.855, 0.692], [47, 36.319, 0, -41.825, 1.94], [47, 36.319, 0, -40.525, 2.507], [47, 36.319, 0, -39.225, 2.476], [47, 36.319, 0, -37.925, 0.761], [47, 36.319, 0, -36.625, 6.264], [47, 36.319, 0, -35.325, 4.426], [5, -25.89, 0, -36.061, 1.186], [5, -24.59, 0, -36.061, 1.609], [5, -23.29, 0, -36.061, 5.791], [5, -21.99, 0, -36.061, 3.387], [5, -20.69, 0, -36.061, 3.192], [5, -19.39, 0, -36.061, 1.747], [5, -0.044, 0, -36.31, 4.133], [5, 1.256, 0, -36.31, 5.458], [5, 2.556, 0, -36.31, 5.377], [5, 3.856, 0, -36.31, 1.46], [5, 5.156, 0, -36.31, 2.006], [5, 6.456, 0, -36.31, 5.422], [5, -35.922, 0, -33.137, 4.526], [5, -35.922, 0, -31.837, 6.223], [5, -35.922, 0, -30.537, 4.198], [5, -35.922, 0, -29.237, 0.169], [5, -35.922, 0, -27.937, 2.683], [5, -35.922, 0, -26.637, 4.332], [18, -35.865, 0, -46.673, 5.56], [18, -35.865, 0, -45.373, 3.849], [18, -35.865, 0, -44.073, 1.542], [18, -35.865, 0, -42.773, 5.215], [18, -35.865, 0, -41.473, 5.342], [18, -35.865, 0, -40.173, 5.716], [18, 54.738, 0, -36.685, 1.84], [18, 56.038, 0, -36.685, 5.458], [18, 57.338, 0, -36.685, 1.092], [18, 58.638, 0, -36.685, 2.917], [18, 59.938, 0, -36.685, 3.365], [18, 61.238, 0, -36.685, 3.004], [4, 55.619, 0, -36.014, 3.87], [4, 56.919, 0, -36.014, 4.257], [4, 58.219, 0, -36.014, 4.155], [4, 59.519, 0, -36.014, 0.9], [4, 60.819, 0, -36.014, 1.75], [4, 62.119, 0, -36.014, 2.276], [8, -35.927, 0, -0.497, 1.451], [8, -35.927, 0, 0.803, 5.613], [8, -35.927, 0, 2.103, 4.83], [8, -35.927, 0, 3.403, 4.774], [8, -35.927, 0, 4.703, 2.428], [8, -35.927, 0, 6.003, 6.037], [4, -28.983, 0, 35.416, 3.848], [4, -27.683, 0, 35.416, 1.195], [4, -26.383, 0, 35.416, 4.758], [4, -25.083, 0, 35.416, 3.181], [4, -23.783, 0, 35.416, 0.06], [4, -22.483, 0, 35.416, 0.973], [8, -40.457, 0, 36.017, 4.847], [8, -39.157, 0, 36.017, 3.031], [8, -37.857, 0, 36.017, 1.762], [8, -36.557, 0, 36.017, 3.338], [8, -35.257, 0, 36.017, 3.778], [8, -33.957, 0, 36.017, 2.047], [47, 31.796, 0, -36.725, 1.611], [47, 33.096, 0, -36.725, 4.019], [47, 34.396, 0, -36.725, 3.824], [47, 35.696, 0, -36.725, 2.842], [47, 36.996, 0, -36.725, 0.609], [47, 38.296, 0, -36.725, 5.855], [19, -59.604, 0, -37.187, 5.672], [5, -59.606, 0, -34.441, 5.512], [20, 15.488, 0, -34.531, 2.61], [20, 46.98, 0, -37.594, 0.847], [5, 4.588, 0, -34.48, 1.313], [5, -38.479, 0, -36.448, 2.861], [5, -10.058, 0, -34.544, 1.746], [6, 55.522, 0, -34.627, 0.315], [8, -62.329, 0, -35.777, 0.525], [5, -15.471, 0, -34.24, 5.143], [6, -31.041, 0, -37.793, 5.348], [10, -62.245, 0, -34.445, 6.071], [19, -21.125, 0, -36.099, 4.329], [8, 65.263, 0, -36.251, 1.564], [19, -56.112, 0, -37.733, 2.625], [19, -31.953, 0, -36.865, 3.452], [8, 30.853, 0, -37.706, 1.176], [6, -2.979, 0, -36.804, 0.436], [5, 52.361, 0, -37.241, 6.248], [19, -30.148, 0, -35.573, 3.663], [5, 73.63, 0, -36.909, 1.224], [11, 9.906, 0, -35.886, 3.809], [20, 30.967, 0, -36.3, 3.73], [6, 32.226, 0, -35.203, 4.112], [10, -39.647, 0, -37.74, 1.256], [6, 12.724, 0, -34.935, 5.151], [20, 33.861, 0, -35.55, 3.949], [19, 19.584, 0, -37.992, 1.253], [20, 0.461, 0, -36.947, 5.997], [11, 27.244, 0, -36.099, 6.233], [20, 78.124, 0, -37.968, 4.865], [8, -1.743, 0, -37.365, 6.109], [20, -1.468, 0, -35.216, 5.286], [8, -17.341, 0, -34.122, 3.326], [10, -21.56, 0, -35.781, 0.707], [6, -80.822, 0, -35.859, 2.084], [5, -37.827, 0, -36.5, 2.055], [5, 6.652, 0, -36.558, 5.105], [20, 16.494, 0, -35.812, 3.859], [19, 15.16, 0, -34.061, 0.075], [5, 38.255, 0, -37.385, 1.869], [19, -66.362, 0, -34.392, 4.674], [20, 20.656, 0, -37.604, 1.151], [10, 14.651, 0, -36.946, 5.233], [11, -49.951, 0, -34.537, 0.223], [20, 20.127, 0, -37.909, 0.409], [11, 10.078, 0, -34.919, 3.557], [6, -40.801, 0, -35.719, 4.102], [20, -37.943, 0, -34.999, 1.695], [8, 43.056, 0, -35.118, 1.024], [10, 25.535, 0, -37.92, 4.958], [8, 62.805, 0, -36.82, 0.404], [19, 13.182, 0, -36.358, 2.952], [10, -18.102, 0, -35.618, 1.592], [10, 5.974, 0, -36.088, 1.942], [19, -13.724, 0, -34.779, 0.711], [5, -12.721, 0, -37.289, 1.265], [10, 12.113, 0, -35.793, 0.957], [11, -64.964, 0, -37.52, 4.488], [10, -78.725, 0, -34.557, 4.137], [19, 4.137, 0, -34.485, 6.273], [5, 79.21, 0, -36.164, 0.218], [20, -47.043, 0, -34.259, 5.41], [19, 19.892, 0, -35.385, 4.854], [5, 45.404, 0, -34.182, 5.066], [19, -57.734, 0, -34.631, 4.367], [10, -47.257, 0, -34.418, 1.804], [11, 56.747, 0, -36.363, 5.647], [8, 2.312, 0, -35.349, 1.187], [19, -27.823, 0, -34.057, 2.87], [20, -55.837, 0, -37.054, 4.029], [19, -15.885, 0, -37.496, 3.214], [19, -74.115, 0, -34.95, 5.129], [19, -54.125, 0, -35.893, 4.124], [20, 21.105, 0, -37.613, 1.076], [5, -29.433, 0, -37.484, 5.628], [8, 17.944, 0, -37.194, 3.958], [10, 62.351, 0, -35.446, 0.091], [5, -66.069, 0, -34.215, 5.291], [6, -28.781, 0, -34.304, 5.829], [20, 79.953, 0, -34.054, 3.159], [10, -18.265, 0, -34.07, 2.216], [10, 15.087, 0, -37.173, 3.981], [5, -23.34, 0, -37.266, 5.94], [5, 53.724, 0, -35.818, 3.734], [19, -75.15, 0, -36.105, 5.668], [6, 45.284, 0, -35.52, 4.098], [6, -14.204, 0, -37.652, 5.468], [6, -40.164, 0, -35.213, 2.581], [8, -1.016, 0, -34.579, 2.926], [20, 27.675, 0, -35.836, 5.89], [11, 14.637, 0, -36.155, 0.357], [10, -81.755, 0, -34.565, 4.519], [6, -41.989, 0, -35.066, 0.749], [5, 10.692, 0, -37.538, 0.347], [20, 63.182, 0, -37.888, 3.168], [10, -48.224, 0, -34.42, 5.57], [8, -32.78, 0, -35.71, 3.958], [6, -20.059, 0, -34.799, 5.153], [10, -11.481, 0, -37.798, 0.459], [11, 39.667, 0, -34.374, 3.581], [8, -36.432, 0, -36.043, 4.275], [20, -17.801, 0, -36.618, 6.202], [19, 42.466, 0, -35.691, 0.181], [10, -65.39, 0, -35.583, 4.1], [11, -3.606, 0, -37.032, 2.455], [6, -33.77, 0, -37.583, 3.208], [10, -17.788, 0, -34.328, 3.146], [5, 49.758, 0, -37.997, 5.532], [20, 51.07, 0, -34.39, 3.916], [8, 73.929, 0, -35.412, 2.904], [6, -57.067, 0, -36.715, 1.985], [8, -67.618, 0, -35.32, 0.74], [20, -26.325, 0, -34.928, 0.24], [5, -4.419, 0, -35.055, 3.621], [19, -32.96, 0, -34.546, 0.819], [19, -78.983, 0, -36.564, 4.439], [5, 34.524, 0, -36.09, 1.442], [11, 46.311, 0, -36.834, 1.702], [20, -54.438, 0, -34.142, 0.192], [19, 13.752, 0, 37.807, 4.817], [11, -4.86, 0, 35.968, 2.87], [6, 30.38, 0, 34.687, 4.225], [8, 3.348, 0, 35.283, 1.063], [5, 41.605, 0, 35.894, 5.017], [19, 51.349, 0, 34.34, 4.377], [11, 81.426, 0, 37.171, 3.175], [5, 72.335, 0, 36.633, 1.683], [6, 32.196, 0, 34.258, 5.216], [20, -43.445, 0, 35.076, 5.183], [20, 71.961, 0, 36.765, 0.336], [11, 47.317, 0, 37.366, 1.142], [10, -63.555, 0, 34.606, 4.334], [6, -79.488, 0, 35.797, 3.45], [8, 55.453, 0, 36.943, 4.704], [20, 6.573, 0, 35.439, 0.244], [5, -5.721, 0, 34.005, 1.773], [5, 3.04, 0, 35.242, 2.969], [8, 11.715, 0, 35.102, 5.827], [20, -46.484, 0, 35.547, 4.021], [8, 55.735, 0, 34.254, 0.268], [19, 29.102, 0, 35.883, 1.518], [10, -40.564, 0, 35.736, 4.042], [6, -42.045, 0, 35.328, 5.613], [19, -15.234, 0, 36.091, 5.055], [11, 41.415, 0, 36.266, 4.204], [8, 18.379, 0, 36.816, 1.46], [19, 63.436, 0, 36.828, 1.825], [10, 47.98, 0, 35.96, 1.411], [19, 0.312, 0, 37.641, 2.393], [11, 53.175, 0, 34.789, 2.045], [5, 37.48, 0, 36.37, 0.918], [10, -54.17, 0, 35.705, 5.249], [10, -55.112, 0, 35.837, 2.553], [11, -16.104, 0, 37.591, 3.06], [5, -47.692, 0, 36.958, 1.078], [5, 66.02, 0, 36.582, 1.654], [20, -56.022, 0, 35.375, 2.319], [8, -70.638, 0, 36.029, 4.828], [5, 17.986, 0, 37.242, 5.444], [6, -44.996, 0, 37.088, 0.171], [10, 73.696, 0, 34.958, 5.714], [11, 8.482, 0, 36.508, 1.694], [5, 72.464, 0, 37.172, 0.757], [5, -33.168, 0, 36.258, 3.459], [5, -28.997, 0, 34.401, 5.701], [20, 12.65, 0, 35.374, 0.38], [10, 42.99, 0, 35.476, 2.24], [11, -34.471, 0, 35.418, 6.14], [11, 2.609, 0, 36.917, 5.052], [6, -35.252, 0, 37.834, 1.766], [8, 34.159, 0, 35.776, 2.944], [8, -9.386, 0, 37.311, 3.633], [20, 77.439, 0, 34.479, 5.341], [8, -11.341, 0, 36.243, 0.932], [10, 1.063, 0, 34.272, 5.08], [6, 68.229, 0, 35.56, 1.258], [5, -51.545, 0, 37.364, 6.134], [5, -66.452, 0, 37.159, 3.62], [6, -25.337, 0, 34.886, 1.944], [10, -37.82, 0, -81.701, 5.334], [5, -34.264, 0, 63.097, 4.596], [8, -35.428, 0, 24.686, 1.449], [19, -36.111, 0, -13.27, 2.123], [6, -36.092, 0, -9.871, 2.514], [19, -35.582, 0, 73.865, 1.196], [20, -36.706, 0, 21.296, 0.012], [10, -35.718, 0, 76.913, 1.241], [10, -34.002, 0, -10.478, 2.158], [20, -37.5, 0, -21.711, 7e-3], [19, -35.144, 0, 12.319, 3.377], [19, -34.272, 0, -74.386, 3.579], [5, -37.45, 0, -28.87, 1.967], [5, -36.735, 0, 72.548, 1.501], [6, -36.17, 0, 42.834, 0.339], [5, -36.404, 0, 76.26, 4.96], [8, -36.495, 0, -46.532, 5.328], [19, -35.348, 0, -49.309, 4.232], [5, -37.587, 0, -21.3, 5.463], [6, -36.884, 0, 38.081, 4.89], [6, -34.116, 0, -50.872, 6.068], [8, -36.514, 0, -52.99, 2.299], [8, -35.721, 0, 16.2, 1.44], [6, -37.789, 0, -12.803, 2.406], [5, -34.665, 0, -1.393, 5.443], [19, -37.975, 0, 16.017, 4.341], [5, -37.52, 0, -74.33, 3.963], [8, -36.567, 0, -53.38, 5.456], [5, -34.506, 0, 6.86, 1.515], [8, -37.166, 0, -40.009, 2.523], [8, -35.729, 0, 11.055, 2.081], [8, -34.813, 0, 2.698, 0.061], [19, -37.851, 0, -64.997, 0.941], [20, -37.835, 0, 27.884, 2.775], [8, -34.862, 0, 10.02, 6.154], [10, -34.612, 0, 37.652, 0.908], [5, -34.812, 0, 41.846, 5.589], [10, -34.965, 0, 58.729, 4.201], [5, -37.148, 0, 61.222, 3.783], [10, -36.947, 0, 25.223, 3.131], [19, -36.118, 0, 2.561, 5.363], [19, -35.429, 0, -78.89, 2.693], [8, -34.195, 0, 59.679, 2.251], [19, -34.282, 0, -49.847, 4.693], [5, -36.012, 0, -63.677, 2.896], [6, -34.53, 0, 4.242, 0.157], [6, -37.289, 0, 32.158, 4.322], [8, -36.813, 0, 2.516, 5.546], [8, -37.343, 0, 30.007, 2.317], [5, -37.016, 0, -76.399, 2.376], [20, -34.8, 0, -2.427, 3.171], [20, -35.693, 0, -19.178, 4.418], [19, -36.388, 0, 68.961, 0.452], [6, -34.814, 0, -66.735, 2.204], [10, -35.308, 0, -45.185, 0.646], [5, -35.88, 0, -41.794, 4.625], [5, -37.13, 0, -10.989, 6.097], [19, -37.679, 0, 50.271, 3.045], [8, -37.172, 0, 17.864, 2.667], [10, 35.756, 0, 27.823, 1.093], [5, 35.791, 0, -22.598, 3.828], [11, 34.684, 0, -18.974, 5.864], [5, 36.617, 0, 54.098, 2.395], [11, 35.979, 0, 19.636, 5.138], [11, 34.531, 0, 55.018, 5.911], [11, 35.032, 0, 27.616, 4.201], [20, 36.267, 0, -0.856, 4.165], [19, 35.591, 0, 31.721, 5.046], [11, 36.567, 0, -16.681, 5.01], [20, 34.823, 0, -8.392, 3.974], [5, 36.02, 0, -58.488, 3.845], [5, 34.612, 0, -35.089, 2.398], [10, 34.795, 0, 4.994, 1.231], [19, 37.822, 0, -50.803, 5.133], [5, 36.477, 0, -10.726, 5.55], [19, 37.661, 0, -43.334, 4.324], [8, 37.343, 0, -19.978, 5.778], [11, 34.3, 0, 26.729, 2.21], [5, 34.28, 0, -14.058, 6.238], [5, 37.349, 0, 15.276, 2.03], [11, 37.988, 0, 63.438, 3.879], [19, 35.43, 0, 75.573, 0.844], [20, 37.546, 0, 4.262, 1.783], [5, 37.26, 0, 42.655, 4.671], [20, 35.025, 0, -32.397, 6.135], [6, 35.516, 0, -33.103, 6.151], [19, 36.926, 0, 74.676, 2.7], [5, 37.05, 0, 62.558, 1.527], [6, 34.2, 0, -74.655, 4.268], [5, 37.808, 0, -16.571, 1.107], [11, 35.525, 0, 24.859, 0.452], [20, 37.364, 0, 24.825, 3.053], [6, 35.857, 0, 10.069, 0.767], [11, 37.601, 0, 48.768, 5.549], [20, 35.834, 0, -27.939, 3.652], [5, 36.767, 0, -56.184, 1.734], [5, 36.755, 0, 47.823, 2.784], [20, 34.178, 0, 39.299, 1.83], [5, 35.6, 0, -52.004, 1.251], [10, 35.101, 0, 25.911, 4.185], [11, 34.738, 0, -50.662, 2.619], [10, 36.299, 0, -52.793, 0.631], [10, 37.748, 0, 23.895, 1.922], [5, 36.367, 0, -63.675, 1.425], [19, 36.962, 0, 64.626, 3.201], [5, 34.754, 0, -37.635, 2.791], [5, 37.34, 0, 58.358, 0.35], [10, 36.187, 0, 64.158, 0.163], [5, 34.73, 0, 0.262, 6.091], [5, 37.529, 0, -5.203, 1.201], [11, 36.94, 0, -1.742, 0.467], [5, 34.093, 0, 46.756, 1.295], [6, 37.986, 0, 47.335, 5.457], [10, 36.601, 0, 46.281, 2.055], [8, 37.445, 0, -41.353, 5.044], [10, 37.466, 0, 35.652, 4.104], [20, 35.835, 0, 79.958, 2.531], [6, 37.461, 0, -37.057, 0.556], [9, 12.42, 0, -20.943, 2.487], [5, -25.928, 0, -9.846, 0.266], [13, -15.315, 0, 1.441, 0.015], [19, -10.041, 0, 10.602, 0.462], [18, -21.579, 0, 14.656, 3.653], [8, 9.365, 0, 4.662, 6.206], [4, -5.582, 0, 0.104, 6.098], [12, -17.648, 0, 13.931, 1.009], [9, 20.177, 0, -18.432, 0.981], [5, 25.175, 0, -22.154, 0.661], [7, 2.268, 0, 17.092, 6.122], [13, 27.501, 0, -0.463, 5.863], [8, -14.245, 0, 24.241, 5.15], [6, 1.256, 0, 6.831, 0.494], [20, 27.823, 0, -4.854, 1.912], [12, -24.869, 0, 25.487, 5.408], [18, -22.069, 0, 2.408, 4.807], [6, 20.26, 0, -3.628, 2.365], [18, 27.791, 0, -17.852, 5.459], [14, -16.876, 0, 3.167, 3.074], [15, -14.983, 0, -21.262, 4.995], [5, 20.71, 0, -17.677, 4.631], [14, -16.247, 0, 1.45, 5.664], [0, -9.393, 0, 3.156, 1e-3], [5, 23.39, 0, -10.709, 3.063], [2, -19.358, 0, -14.126, 3.868], [0, 17.039, 0, 0.837, 0.562], [9, 24.477, 0, -3.423, 2.815], [16, 10.729, 0, 2.794, 0.523], [4, 21.52, 0, -25.061, 0.247], [10, 27.021, 0, 11.448, 4.729], [15, 8.071, 0, 25.038, 0.485], [0, -14.419, 0, -7.651, 2.722], [6, 27.799, 0, 12.1, 3.093], [7, 25.55, 0, 16.127, 6.275], [4, -10.597, 0, -6.371, 1.607], [4, -0.729, 0, 4.821, 3.62], [15, 4.025, 0, 7.23, 4.611], [20, 26.874, 0, -26.971, 3.57], [15, 15.631, 0, 10.242, 5.348], [21, -26.511, 0, -9.827, 5.823], [9, -7.552, 0, -10.438, 1.991], [6, -14.606, 0, 2.969, 5.114], [10, 18.029, 0, -11.813, 1.392], [19, -5.981, 0, -12.954, 0.487], [20, 26.021, 0, 18.117, 4.746], [9, 0.736, 0, 18.198, 0.499], [6, -3.516, 0, 18.599, 1.846], [7, -20.522, 0, 1.735, 1.005], [19, 15.248, 0, 24.708, 2.775], [5, 6.108, 0, 8.812, 4.092], [0, 6.849, 0, -13.244, 0.762], [19, 22.616, 0, -2.729, 1.156], [0, -11.097, 0, 24.151, 0.293], [5, 7.415, 0, 6.427, 2.015], [18, -24.48, 0, -17.551, 0.487], [9, -0.378, 0, -3.949, 5.483], [16, 3.085, 0, 20.435, 6.189], [8, -18.439, 0, -27.749, 1.604], [18, -0.721, 0, 19.213, 5.17], [2, 0.436, 0, 14.417, 3.995], [4, 0.842, 0, 8.6, 3.382], [4, 0.553, 0, 7.801, 0.803], [4, -0.187, 0, 6.271, 3.216], [4, -0.634, 0, 5.548, 5.942], [4, -1.129, 0, 4.858, 2.457], [4, -1.671, 0, 4.203, 0.234], [4, -2.257, 0, 3.587, 3.238], [4, -2.883, 0, 3.013, 4.467], [16, -3.432, 0, -16.143, 1.572], [16, -2.956, 0, -16.847, 5.126], [16, -2.519, 0, -17.576, 3.152], [16, -2.121, 0, -18.327, 2.662], [16, -1.765, 0, -19.099, 3.183], [16, -1.45, 0, -19.888, 2.905], [16, -1.178, 0, -20.694, 4.954], [10, -9.317, 0, 24.577, 5.116], [10, -8.716, 0, 25.179, 0.011], [10, -8.163, 0, 25.824, 5.563], [10, -7.662, 0, 26.511, 4.308], [10, -7.215, 0, 27.234, 1.641], [10, -6.825, 0, 27.989, 4.918], [10, -6.494, 0, 28.772, 6.056], [10, -6.225, 0, 29.578, 0.85], [4, -24.35, 0, -16.413, 3.015], [4, -23.985, 0, -17.181, 4.39], [4, -23.688, 0, -17.977, 0.48], [4, -23.461, 0, -18.797, 2.205], [4, -23.305, 0, -19.632, 4.616], [4, -23.223, 0, -20.478, 6.249], [4, -23.214, 0, -21.328, 0.345], [4, -23.278, 0, -22.176, 4.836], [11, -5.215, 0, 13.288, 4.741], [11, -4.845, 0, 14.054, 1.068], [11, -4.509, 0, 14.835, 4.332], [11, -4.21, 0, 15.63, 1.16], [11, -3.947, 0, 16.438, 2.395], [11, -3.721, 0, 17.258, 4.748], [11, -3.532, 0, 18.087, 6.054], [11, -3.381, 0, 18.923, 3.632], [7, 12.558, 0, 25.88, 2.597], [7, 12.901, 0, 25.102, 5.4], [7, 13.328, 0, 24.367, 5.848], [7, 13.833, 0, 23.683, 5.879], [7, 14.411, 0, 23.06, 5.752], [7, 15.054, 0, 22.504, 0.053], [7, 15.755, 0, 22.023, 1.996], [7, 16.505, 0, 21.623, 3.473], [2, -14.982, 0, 3.034, 5.232], [2, -15.151, 0, 2.201, 1.095], [2, -15.588, 0, 0.559, 6.208], [2, -15.855, 0, -0.248, 5.461], [2, -16.154, 0, -1.044, 3.082], [2, -16.484, 0, -1.827, 1.594], [2, -16.846, 0, -2.596, 1.437], [2, -17.238, 0, -3.351, 5.62], [19, 2.582, 4.2, -69.527, 0.389], [4, 4.008, 0.732, -76.967, 3.518], [15, 14.568, 0.943, -71.94, 2.451], [11, 2.192, 3.912, -53.986, 4.149], [18, 14.529, 0.856, -51.955, 3.444], [8, 1.846, 1.503, -49.27, 3.345], [13, -7.174, 1.245, -71.497, 4.017], [12, 6.276, 0.464, -46.371, 3.246], [11, -11.794, 0.309, -56.294, 5.93], [10, 8.415, 4.339, -67.908, 0.421], [7, 14.175, 2.212, -67.323, 5.103], [4, -1.322, 0.826, -75.572, 6.043], [10, -8.075, 0, -46.476, 2.928], [13, -10.342, 1.653, -65.862, 1.758], [19, 3.497, 5.84, -65.558, 0.899], [0, 12.24, 2.09, -53.85, 3.299], [21, -3.809, 1.46, -51.453, 2.992], [7, -2.231, 4.741, -60.035, 1.973], [20, -1.811, 0.084, -78.865, 1.365], [10, -16.361, 0, -44.192, 0.494], [11, -8.219, 0, -43.296, 5.139], [15, 16.246, 1.559, -65.997, 5.427], [15, -11.622, 0, -42.891, 5.932], [9, 19.529, 0, -78.602, 3.571], [11, 17.424, 0.356, -52.953, 6.05], [10, 7.045, 0.649, -47.173, 0.769], [9, -8.169, 1.875, -61.906, 1.589], [7, -5.314, 2.23, -68.82, 1.989], [10, -0.41, 5.084, -58.383, 5.009], [5, -6.358, 1.687, -54.866, 5.614], [18, 8.199, 5.693, -62.117, 0.633], [7, 14.374, 1.764, -55.38, 5.962], [9, -9.513, 1.527, -70.829, 0.101], [18, -19.505, 0, -42.271, 1.114], [5, 8.228, 1.206, -74.978, 3.811], [5, 8.423, 5.605, -62.565, 1.034], [2, -2.51, 0.574, -47.912, 4.982], [14, 3.913, 4.779, -55.673, 1.044], [7, 6.772, 5.745, -64.86, 0.832], [20, 6.748, 5.804, -64.489, 2.018], [11, -15.527, 1.271, -75.232, 5.011], [2, 7.569, 0.069, -44.415, 0.28], [0, 10.557, 0.082, -79.058, 4.796], [1, -13.617, 0, -45.747, 4.482], [5, -12.677, 0, -43.899, 2.578], [5, 3.369, 0.125, -44.516, 2.352], [14, 12.34, 0.042, -78.947, 0.423], [12, -1.816, 3.53, -68.636, 3.886], [5, -14.905, 1.008, -76.034, 1.237], [4, 6.392, 2.117, -73.407, 0.092], [19, -16.494, 0.678, -76.826, 4.131], [8, -9.857, 1.459, -71.387, 1.097], [4, 10.445, 2.331, -71.213, 4.903], [6, -10.737, 0.916, -61.404, 4.04], [21, 18.42, 0.556, -67.617, 0.221], [18, -11.752, 1.631, -72.459, 2.099], [21, 0.636, 5.473, -65.342, 1.877], [10, 5.601, 0.115, -79.837, 6.02], [14, 5.77, 2.057, -50.39, 1.831], [11, 15.444, 1.763, -57.3, 1.554], [4, -9.193, 0, -44.613, 4.005], [5, -18.433, 0, -53.664, 5.023], [13, -2.041, 4.769, -64.013, 2.476], [13, -4.57, 3.575, -63.856, 3.477], [13, -5.371, 3.204, -63.574, 3.294], [13, -6.126, 2.849, -63.183, 3.413], [13, -7.439, 2.229, -62.109, 0.011], [1, 11.955, 0.686, -74.911, 0.96], [1, 12.629, 0.407, -75.428, 1.132], [1, 13.261, 0.277, -75.998, 5.821], [1, 14.378, 0.103, -77.277, 2.471], [1, 14.856, 8e-3, -77.98, 2.509], [1, 15.277, 2e-3, -78.718, 3.267], [1, 15.638, 0, -79.488, 6.275], [1, 15.937, 0, -80.284, 2.99], [13, 6.842, 0.831, -47.659, 1.037], [13, 7.414, 0.581, -47.03, 0.643], [13, 7.93, 0.393, -46.354, 1.886], [13, 8.388, 0.232, -45.638, 1.905], [13, 8.784, 0.09, -44.886, 3.209], [13, 9.116, 0.013, -44.104, 6.233], [13, 9.381, 1e-3, -43.296, 3.042], [13, 9.577, 0, -42.469, 6.04], [16, -12.798, 0.1, -56.396, 5.469], [16, -12.567, 0.127, -55.578, 1.177], [16, -12.233, 0.13, -54.796, 5.211], [16, -11.802, 0.162, -54.064, 0.905], [16, -11.281, 0.196, -53.392, 0.651], [16, -10.679, 0.161, -52.792, 4.668], [16, -10.005, 0.219, -52.274, 3.454], [16, -9.271, 0.282, -51.845, 1.547], [16, -8.488, 0.404, -51.514, 4.965], [9, -3.131, 2.766, -69.455, 3.707], [9, -2.284, 3.106, -69.385, 5.789], [9, -1.439, 3.388, -69.286, 2.029], [9, -0.599, 3.707, -69.159, 2.964], [9, 0.237, 4.026, -69.003, 5.032], [9, 1.067, 4.245, -68.819, 2.294], [9, 1.89, 4.505, -68.607, 3.021], [9, 2.705, 4.761, -68.366, 4.79], [9, 3.512, 4.896, -68.099, 0.208], [5, -11.13, 0.604, -58.843, 2.443], [5, -11.975, 0.402, -58.934, 3.054], [5, -12.825, 0.185, -58.937, 2.947], [5, -13.671, 0.117, -58.853, 3.789], [5, -14.503, 0.076, -58.681, 5.34], [5, -15.314, 0.03, -58.425, 6.023], [5, -16.834, 5e-3, -57.668, 4.172], [11, 3.637, 2.913, -51.956, 1.158], [11, 2.798, 2.98, -52.094, 0.126], [11, 1.978, 3.01, -52.318, 4.596], [11, 1.186, 3.062, -52.625, 1.755], [11, 0.428, 3.137, -53.011, 2.854], [11, -0.285, 3.218, -53.473, 3.443], [11, -0.948, 3.293, -54.005, 2.518], [11, -1.552, 3.352, -54.603, 2.974], [11, -2.092, 3.45, -55.259, 3.605], [8, -15.968, 0, 47.17, 5.997], [13, -17.318, -1.227, 67.958, 5.098], [9, -10.902, 0, 43.342, 4.652], [8, -7.667, 0, 75.001, 0.174], [1, -19.259, -0.443, 58.45, 2.664], [11, -11.436, 0, 48.304, 2.981], [5, 13.895, 0, 55.446, 3.94], [11, -14.326, 0, 79.429, 0.928], [19, 4.65, 0, 61.763, 3.124], [18, -7.657, -7e-3, 54.72, 5.145], [2, -10.646, -1.137, 59.645, 3.357], [2, -4.258, 0, 45.954, 0.017], [5, 2.338, 0, 75.357, 0.817], [4, -0.323, 0, 71.314, 3.284], [1, 5.644, 0, 70.377, 2.015], [13, -6.123, -0.341, 66.276, 2.903], [18, 19.176, 0.919, 71.247, 3.54], [14, 13.349, 0.275, 63.12, 5.764], [0, 11.982, 0, 42.109, 2.631], [10, 1.951, 0, 43.133, 5.52], [8, 2.151, 0, 68.012, 4.361], [10, 11.967, 0, 47.876, 4.504], [2, -6.737, -1e-3, 72.956, 3.075], [14, -7.235, 0, 51.118, 0.863], [9, -8.066, 0, 79.623, 3.409], [18, -3.827, 0, 81.502, 0.519], [8, 6.025, 0, 62.872, 0.536], [8, 5.451, 0, 73.821, 3.625], [19, -9.85, -0.447, 57.358, 2.615], [13, -18.187, 0, 43.359, 6.218], [5, -4.902, 0, 43.909, 0.291], [11, -5.415, 0, 53.974, 1.135], [9, 17.835, 0, 57.891, 3.129], [13, 15.564, 0, 52.337, 1.09], [18, 18.447, 0, 54.756, 2.165], [10, 15.396, 0, 49.702, 5.292], [8, 7.725, 0, 46.121, 3.749], [20, -2.983, 0, 51.039, 0.14], [6, 0.222, 0, 59.964, 6.077], [9, -10.405, -0.112, 72.754, 3.426], [5, -7.032, -0.354, 58.896, 0.56], [15, -0.306, 0, 46.261, 2.306], [21, -3.429, -1e-3, 69.684, 3.8], [12, 13.248, 0, 43.53, 4.958], [0, -17.154, 0, 78.801, 3.501], [15, 7.896, 0, 80.68, 3.791], [10, 5.709, 0, 65.02, 1.378], [13, -10.919, -0.018, 74.939, 6.114], [15, 19.464, 1.23, 69.969, 5.217], [10, -6.167, -0.092, 70.031, 3.701], [11, -0.577, 0, 53.028, 1.138], [18, -15.115, -0.02, 52.524, 2.542], [13, -19.477, -0.037, 72.884, 0.652], [10, 11.057, 0, 56.727, 3.153], [11, 9.305, 0.025, 66.099, 4.809], [10, -0.317, 0, 66.458, 2.647], [11, -16.175, 0, 43.257, 4.575], [10, 6.462, 0, 71.303, 4.08], [11, 12.203, 0.077, 63.058, 3.808], [13, 12.038, 0.63, 68.873, 4.62], [1, -6.533, 0, 76.081, 2.021], [10, -2.204, 0, 67.283, 1.211], [10, -1.598, 0, 67.878, 1.882], [10, -1.003, 0, 68.485, 3.908], [10, -0.421, 0, 69.105, 2.24], [10, 0.149, 0, 69.736, 4.82], [10, 0.706, 0, 70.378, 5.808], [10, 1.249, 0, 71.031, 1.645], [10, 1.78, 0, 71.696, 1.567], [10, 2.296, 0, 72.37, 1.486], [13, 7.892, 0, 64.74, 3.131], [13, 7.269, 0, 65.318, 3.768], [13, 6.656, 0, 65.907, 4.963], [13, 6.055, 0, 66.508, 0.211], [13, 5.464, 0, 67.119, 1.082], [13, 4.884, 0, 67.74, 5.188], [13, 4.316, 0, 68.373, 1.961], [13, 3.76, 0, 69.015, 1.327], [13, 3.215, 0, 69.667, 2.63], [16, 12.784, 0.088, 62.47, 3.298], [16, 13.532, 0.244, 62.875, 2.769], [16, 14.299, 0.396, 63.241, 2.556], [16, 15.084, 0.638, 63.567, 4.154], [16, 15.884, 0.868, 63.853, 0.342], [16, 16.698, 0.959, 64.096, 0.875], [16, 17.524, 1.04, 64.298, 1.9], [16, 18.359, 1.088, 64.457, 3.314], [16, 19.201, 0.966, 64.573, 0.273], [20, 6.065, 0, 47.237, 2.866], [20, 6.581, 0, 47.912, 1.895], [20, 7.158, 0, 48.537, 3.823], [20, 7.79, 0, 49.105, 1.077], [20, 8.473, 0, 49.61, 1.054], [20, 9.201, 0, 50.05, 5.49], [20, 9.966, 0, 50.42, 0.378], [20, 10.763, 0, 50.716, 4.459], [10, 9.19, 0, 59.015, 2.656], [10, 8.61, 0, 58.394, 1.174], [10, 8.102, 0, 57.713, 1.07], [10, 7.672, 0, 56.98, 5.845], [11, -17.549, 0, 75.601, 1.233], [11, -17.784, 0, 76.418, 5.949], [11, -18.12, 0, 77.199, 0.512], [11, -18.551, 0, 77.931, 2.848], [11, -19.071, 0, 78.604, 2.206], [11, -19.671, 0, 79.206, 0.769], [11, -20.342, 0, 79.728, 0.462], [11, -21.073, 0, 80.162, 5.778], [11, -21.852, 0, 80.501, 5.325], [9, 4.526, 0, 44.695, 6.051], [9, 5.324, 0, 44.987, 1.673], [9, 6.11, 0, 45.311, 0.822], [9, 6.882, 0, 45.666, 5.804], [9, 8.38, 0, 46.469, 3.435], [9, 9.104, 0, 46.915, 5.467], [9, 9.809, 0, 47.391, 4.003], [9, 10.494, 0, 47.894, 5.015], [10, -76.023, 0, -15.917, 6.259], [14, -58.87, 0, 11.081, 4.765], [1, -57.425, 0, 6.064, 2.149], [1, -61.279, 0, 14.828, 0.129], [16, -46.777, 0, 8.328, 4.11], [0, -65.284, 0, -17.903, 4.577], [16, -42.608, 0, -4.991, 0.87], [12, -53.978, 0, -2.258, 1.535], [10, -78.402, 0, 15.064, 2.736], [4, -44.574, 0, -6.151, 5.737], [10, -55.878, 0, -1.123, 3.15], [5, -46.291, 0, 8.235, 1.787], [5, -64.864, 0, -0.198, 3.24], [11, -73.524, 0, -11.835, 1.113], [21, -67.439, 0, 8.825, 2.951], [2, -64.37, 0, 1.047, 0.758], [4, -62.315, 0, 8.767, 4.87], [13, -57.153, 0, 3.858, 0.974], [16, -61.7, 0, 6.811, 6.017], [20, -59.138, 0, -1.971, 3.787], [10, -69.616, 0, 19.812, 0.485], [7, -56.706, 0, -8.662, 0.053], [20, -79.206, 0, 0.628, 1.959], [5, -79.579, 0, -5.264, 0.721], [16, -45.588, 0, 13.84, 2.804], [12, -53.361, 0, -1.098, 3.265], [10, -64.237, 0, -12.353, 7e-3], [6, -55.92, 0, -11.154, 5.922], [11, -81.173, 0, 4.834, 3.253], [18, -47.506, 0, -9.794, 6.187], [11, -55.794, 0, 0.449, 2.465], [4, -51.132, 0, 13.937, 2.729], [20, -72.682, 0, 13.405, 4.92], [7, -42.404, 0, 18.254, 3.718], [10, -45.461, 0, -2.771, 4.55], [6, -66.502, 0, -9.201, 4.078], [10, -56.662, 0, 19.764, 4.744], [5, -51.247, 0, -17.5, 2.177], [2, -59.449, 0, -5.678, 3.777], [10, -47.178, 0, 7.165, 0.262], [21, -66.499, 0, 12.993, 2.913], [7, -63.558, 0, 10.442, 3.103], [18, -70.273, 0, 7.247, 5.49], [5, -63.241, 0, 3.001, 0.827], [5, -61.427, 0, -18.231, 5.488], [10, -70.266, 0, -11.83, 1.361], [12, -62.399, 0, -15.965, 3.598], [14, -71.779, 0, 6.925, 4.227], [1, -59.767, 0, -5.459, 2.612], [5, -65.785, 0, 11.59, 5.041], [19, -44.574, 0, 7.827, 2.277], [10, -57.686, 0, -14.948, 2.139], [11, -48.839, 0, 17.742, 4.771], [13, -46.541, 0, 17.253, 5.851], [10, -68.286, 0, -5.901, 5.489], [5, -52.019, 0, -5.485, 2.608], [10, -69.839, 0, -2.627, 3.493], [12, -64.468, 0, 8.772, 1.796], [20, -53.562, 0, -11.589, 2.309], [20, -55.086, 0, -10.845, 0.807], [20, -55.773, 0, -10.343, 5.348], [20, -56.395, 0, -9.764, 6.161], [20, -56.944, 0, -9.115, 1.434], [20, -57.413, 0, -8.406, 3.907], [20, -57.795, 0, -7.647, 6.028], [20, -58.085, 0, -6.848, 2.455], [10, -57.447, 0, 11.43, 0.244], [10, -56.625, 0, 11.645, 2.592], [10, -55.049, 0, 12.279, 5.634], [10, -54.308, 0, 12.695, 4.156], [10, -52.943, 0, 13.706, 4.373], [10, -52.33, 0, 14.295, 1.33], [10, -51.769, 0, 14.934, 5.881], [4, -69.922, 0, -17.356, 2.351], [4, -70.755, 0, -17.185, 1.635], [4, -71.6, 0, -17.09, 0.272], [4, -72.449, 0, -17.072, 0.602], [4, -73.297, 0, -17.131, 0.224], [4, -74.136, 0, -17.267, 2.195], [4, -74.96, 0, -17.478, 3.212], [4, -75.76, 0, -17.763, 0.62], [4, -76.532, 0, -18.12, 1.159], [10, -58.547, 0, -13.67, 4.269], [10, -59.276, 0, -13.232, 0.897], [10, -59.985, 0, -12.763, 2.926], [10, -60.671, 0, -12.262, 0.09], [10, -61.335, 0, -11.73, 0.781], [10, -61.974, 0, -11.17, 3.131], [10, -62.587, 0, -10.581, 4.467], [10, -63.731, 0, -9.324, 4.86], [11, -43.512, 0, 14.843, 5.994], [11, -44.327, 0, 14.601, 2.516], [11, -45.113, 0, 14.276, 6.19], [11, -47.212, 0, 12.845, 3.751], [11, -47.802, 0, 12.232, 3.964], [11, -48.326, 0, 11.563, 5.429], [11, -48.778, 0, 10.843, 5.521], [4, -63.847, 0, 7.109, 4.008], [4, -64.212, 0, 6.342, 2.723], [4, -64.519, 0, 5.549, 3.532], [4, -64.766, 0, 4.736, 4.408], [4, -64.953, 0, 3.907, 0.501], [4, -65.077, 0, 3.066, 4.755], [4, -65.138, 0, 2.218, 1.705], [4, -65.137, 0, 1.368, 3.411], [4, -65.072, 0, 0.52, 2.329], [16, -66.132, 0, -3.199, 2.971], [16, -66.533, 0, -2.449, 4.18], [16, -67.007, 0, -1.744, 0.762], [16, -67.55, 0, -1.089, 3.357], [16, -68.155, 0, -0.492, 2.132], [16, -68.817, 0, 0.041, 3.548], [16, -69.529, 0, 0.505, 3.241], [4, 66.699, 0, 17.004, 1.091], [5, 55.502, 0, -4.909, 5.734], [5, 74.502, 0, 14.714, 2.976], [0, 64.063, 0, 16.624, 2.388], [1, 69.618, 0, -17.428, 3.919], [12, 65.839, 0, -9.09, 0.327], [19, 55.723, 0, 16.308, 0.758], [1, 43.117, 0, 6.492, 3.057], [4, 81.734, 0, 17.473, 4.999], [15, 42.448, 0, -16.738, 3.571], [10, 78.501, 0, -7.034, 0.76], [15, 64.525, 0, -8.365, 5.34], [18, 68.882, 0, -11.448, 3.436], [20, 53.838, 0, -14.701, 0.761], [15, 75.049, 0, 0.422, 2.072], [9, 69.344, 0, -5.828, 3.014], [15, 62.399, 0, 12.124, 5.688], [19, 55.43, 0, 1.024, 5.201], [11, 64.821, 0, 8.435, 4.74], [8, 58.052, 0, 17.693, 2.424], [16, 72.664, 0, -14.019, 2.284], [13, 60.111, 0, 9.68, 4.419], [8, 59.89, 0, 15.82, 0.272], [5, 49.055, 0, -12.057, 5.605], [21, 42.149, 0, -2.889, 2.98], [1, 65.362, 0, -14, 0.859], [7, 54.816, 0, 2.158, 0.985], [5, 64.034, 0, -12.949, 2.208], [15, 53.966, 0, -17.339, 1.193], [12, 56.98, 0, 14.339, 5.382], [10, 73.059, 0, 17.151, 4.459], [4, 62.108, 0, 3.883, 6.025], [14, 42.242, 0, 0.394, 1.549], [19, 66.559, 0, -19.42, 5.961], [12, 43.416, 0, -10.78, 4.55], [10, 72.72, 0, 9.876, 4.66], [11, 50.621, 0, -8.046, 1.485], [8, 42.585, 0, 14.988, 3.453], [5, 81.082, 0, -13.391, 4.504], [8, 78.375, 0, 4.28, 2.545], [2, 48.255, 0, 16.807, 2.478], [21, 46.578, 0, -13.469, 6.129], [16, 50.605, 0, 3.517, 5.541], [10, 56.937, 0, -2.507, 6.126], [8, 60.921, 0, 15.719, 1.952], [7, 79.779, 0, -2.651, 4.102], [5, 77.428, 0, 7.818, 1.308], [2, 68.794, 0, -5.748, 4.136], [0, 80.091, 0, -14.808, 1.561], [9, 51.597, 0, 6.985, 3.592], [18, 68.008, 0, 16.185, 2.721], [21, 51.949, 0, 8.388, 2.479], [10, 61.307, 0, -2.287, 0.437], [9, 68.401, 0, 11.398, 5.585], [16, 48.275, 0, -12.695, 2.054], [14, 64.853, 0, -6.164, 3.152], [9, 78.541, 0, 17.769, 0.163], [10, 54.478, 0, -17.156, 1.407], [10, 55.098, 0, -16.575, 4.235], [10, 55.639, 0, -15.919, 5.239], [10, 56.093, 0, -15.2, 4.347], [5, 63.925, 0, -11.669, 2.328], [5, 64.752, 0, -11.868, 1.838], [5, 65.549, 0, -12.163, 1.712], [4, 63.102, 0, 14.209, 2.397], [4, 63, 0, 15.053, 1.691], [4, 62.938, 0, 15.9, 0.791], [4, 62.914, 0, 16.75, 4.06], [4, 62.93, 0, 17.6, 0.229], [4, 62.985, 0, 18.448, 4.036], [4, 63.078, 0, 19.293, 1.163], [4, 63.211, 0, 20.132, 5.528], [4, 63.382, 0, 20.965, 0.726], [20, 56.615, 0, 15.356, 3.417], [20, 57.194, 0, 16.952, 0.992], [20, 57.384, 0, 17.781, 4.232], [20, 57.505, 0, 18.622, 2.163], [20, 57.539, 0, 20.32, 5.395], [20, 57.452, 0, 21.166, 3.012], [20, 57.295, 0, 22.001, 0.758], [16, 65.72, 0, 19.399, 0.628], [16, 66.52, 0, 19.689, 0.703], [16, 67.297, 0, 20.033, 3.544], [1, 57.991, 0, 3.122, 2.691], [1, 58.504, 0, 3.8, 3.342], [1, 58.941, 0, 4.529, 4.368], [1, 59.297, 0, 5.301, 0.633], [1, 59.57, 0, 6.106, 2.164], [1, 59.755, 0, 6.935, 0.893], [1, 59.851, 0, 7.78, 2.526], [1, 59.856, 0, 8.63, 2.702], [1, 59.77, 0, 9.476, 1.034], [21, 47.088, 0, -6.344, 5.969], [21, 47.681, 0, -5.735, 5.626], [6, -69.762, 0.013, -44.824, 5.38], [13, -46.382, 0, -49.522, 3.827], [11, -63.509, 0.957, -55.272, 0.437], [8, -62.904, 0.235, -68.428, 3.416], [14, -44.463, 0, -57.462, 5.436], [21, -78.524, 0, -42.404, 0.761], [10, -46.668, 0, -60.237, 3.151], [15, -79.032, 0, -62.61, 2.316], [19, -78.051, 0, -68.188, 1.204], [8, -67.134, 0.753, -60.115, 3.382], [21, -63.712, 0.213, -47.44, 5.643], [6, -62.589, 0.262, -68.175, 3.027], [1, -46.574, 0, -51.611, 2.175], [11, -51.68, 8e-3, -68.886, 1.277], [5, -47.076, 0, -46.695, 0.994], [0, -61.869, 0.449, -49.687, 5.882], [20, -70.694, 0.283, -53.119, 4.686], [13, -79.115, 0, -77.356, 5.609], [10, -68.838, 0.135, -67.34, 3.963], [8, -42.885, 0, -67.007, 2.761], [11, -79.305, 0, -66.63, 1.272], [20, -75.047, 0.012, -51.365, 1.353], [6, -45.251, 0, -69.559, 1.472], [1, -58.392, 0.383, -49.898, 2.5], [16, -76.041, 0.011, -61.165, 3.055], [13, -55.349, 0.017, -70.218, 4.471], [11, -63.874, 0.756, -52.861, 2.545], [12, -58.356, 0.22, -48.156, 0.051], [5, -49.095, 9e-3, -64.517, 3.978], [2, -70.942, 0.348, -60.447, 5.449], [1, -60.749, 0.853, -53.763, 0.505], [12, -43.103, 0, -55.473, 0.858], [1, -66.376, 0.624, -52.841, 6.006], [10, -49.445, 0, -42.166, 1.867], [19, -61.949, 1.073, -57.912, 1.2], [21, -60.334, 0.768, -63.136, 4.299], [19, -73.208, 0, -45.086, 0.114], [21, -79.695, 0, -47.807, 3.158], [14, -59.678, 0.244, -47.871, 3.789], [4, -65.267, 0, -81.175, 0.558], [4, -70.667, 0, -74.973, 0.09], [15, -56.589, 0.689, -55.145, 4.476], [8, -63.414, 0.11, -45.912, 1.59], [15, -45.564, 0, -53.433, 0.271], [5, -73.239, 0.167, -57.478, 2.75], [20, -53.024, 0.047, -67.774, 5.899], [14, -59.112, 0.072, -45.621, 0.463], [11, -63.793, 0.237, -68.221, 3.901], [21, -74.184, 0.074, -61.059, 5.989], [8, -59, 0.971, -57.591, 3.306], [13, -64.206, 0.048, -71.037, 5.41], [9, -65.114, 0.493, -65.358, 1.81], [2, -45.876, 0, -42.934, 5.502], [11, -61.049, 0.551, -65.336, 1.008], [5, -47.704, 0.021, -56.879, 0.339], [6, -59.421, 1.004, -57.462, 1.398], [19, -42.338, 0, -52.373, 5.275], [21, -46.882, 0, -79.468, 4.027], [11, -77.055, 0, -65.054, 5.909], [11, -77.685, 0, -64.483, 2.309], [11, -78.257, 0, -63.854, 0.926], [11, -78.764, 0, -63.172, 3.444], [11, -79.571, 0, -61.678, 5.596], [11, -79.861, 0, -60.879, 2.491], [11, -80.073, 0, -60.056, 3.639], [11, -80.204, 0, -59.216, 1.405], [21, -48.782, 0.047, -59.955, 2.475], [21, -48.532, 0.042, -59.143, 4.455], [21, -47.968, 0.03, -57.539, 0.836], [21, -47.321, 9e-3, -55.967, 2.745], [21, -46.967, 3e-3, -55.194, 5.571], [21, -46.593, 0, -54.431, 1.167], [21, -46.199, 0, -53.678, 2.273], [8, -81.513, 0, -52.626, 0.84], [8, -82.36, 0, -52.696, 4.752], [8, -83.208, 0, -52.763, 2.514], [8, -84.055, 0, -52.826, 2.939], [8, -84.903, 0, -52.887, 5.453], [8, -85.751, 0, -52.945, 0.241], [8, -86.6, 0, -52.999, 0.36], [8, -87.448, 0, -53.051, 4.881], [8, -88.297, 0, -53.099, 0.08], [21, -56.919, 0.031, -70.876, 1.033], [21, -56.907, 0.018, -71.726, 5.114], [21, -56.841, 4e-3, -72.574, 4.978], [21, -56.72, 0, -73.415, 3.806], [21, -56.546, 0, -74.247, 3.489], [21, -56.319, 0, -75.066, 6.233], [21, -56.04, 0, -75.869, 2.158], [21, -55.71, 0, -76.652, 0.744], [21, -55.33, 0, -77.413, 4.562], [9, -81.734, 0, -63.365, 3.271], [9, -82.466, 0, -62.933, 5.541], [9, -83.227, 0, -62.554, 3.706], [9, -84.013, 0, -62.232, 1.329], [9, -84.821, 0, -61.966, 4.305], [9, -85.645, 0, -61.759, 5.889], [9, -86.482, 0, -61.612, 2.95], [9, -87.328, 0, -61.525, 4.274], [9, -88.178, 0, -61.5, 4.082], [1, -49.895, 0.044, -52.676, 2.592], [1, -49.098, 0.02, -52.973, 2.069], [1, -48.279, 8e-3, -53.201, 3.51], [1, -47.444, 3e-3, -53.357, 5.836], [1, -46.598, 0, -53.441, 3.242], [1, -44.9, 0, -53.389, 5.248], [1, -44.061, 0, -53.253, 1.855], [1, -43.237, 0, -53.046, 0.235], [8, -43.973, 0, -59.575, 1.587], [8, -44.807, 0, -59.735, 0.592], [8, -45.654, 0, -59.812, 5.74], [8, -46.504, 0, -59.806, 4.341], [8, -47.349, 0.013, -59.717, 4.04], [8, -48.182, 0.033, -59.546, 4.263], [8, -49.777, 0.093, -58.964, 3.179], [8, -50.524, 0.152, -58.558, 0.238], [15, 50.598, 0.379, -68.485, 4.964], [2, 50.704, 0.669, -69.823, 1.172], [9, 74.411, 0, -45.245, 3.877], [13, 47.606, 0, -47.999, 4.749], [12, 65.245, 0.313, -73.108, 2.089], [11, 77.017, 0.063, -80.023, 2.861], [13, 76.915, 0.128, -66.427, 0.722], [14, 43.969, 0, -48.651, 2.013], [18, 62.813, 1.441, -64.205, 5.948], [4, 65.259, 1.144, -62.787, 5.315], [8, 70.379, 0, -43.195, 3.928], [6, 55.431, 0.391, -72.008, 3.645], [5, 77.852, 0, -60.893, 3.272], [12, 44.676, 0.129, -69.799, 2.646], [7, 45.154, 0, -49.173, 2.8], [8, 76.27, 0.149, -79.232, 2.012], [8, 42.4, 0.04, -75.841, 3.977], [18, 43.081, 0.03, -68.821, 3.383], [10, 54.434, 0.919, -58.942, 1.834], [7, 44.307, 0.038, -78.755, 5.607], [7, 77.614, 0.098, -66.372, 5.688], [1, 76.09, 0.805, -75.353, 5.026], [2, 69.462, 1.089, -67.991, 3.298], [9, 77.135, 0.205, -77.63, 5.635], [2, 46.662, 0, -50.677, 1.708], [5, 63.39, 0.011, -49.73, 5.869], [11, 79.04, 0, -46.275, 0.612], [5, 48.154, 0, -51.507, 5.059], [15, 77.243, 0.387, -68.191, 0.544], [16, 43.667, 0.14, -71.541, 0.011], [14, 54.914, 0, -48.903, 1.423], [10, 46.917, 0, -43.962, 4.663], [11, 58.373, 1.421, -58.777, 3.289], [0, 76.654, 0.105, -65.884, 5.072], [18, 45.812, 0, -55.522, 2.822], [13, 79.368, 0, -62.102, 3.471], [7, 74.94, 0.08, -64.525, 6.274], [9, 47.903, 0.029, -57.487, 0.913], [14, 42.423, 0.072, -73.733, 4.972], [20, 76.853, 0, -56.427, 1.869], [7, 81.64, 2e-3, -70.105, 5.855], [4, 47.916, 0.231, -79.504, 0.888], [19, 63.065, 0, -44.833, 2.49], [10, 42.78, 0.103, -74.469, 5.241], [12, 46.961, 8e-3, -57.551, 3.117], [2, 69.095, 1e-3, -80.902, 3.626], [9, 60.182, 0, -76.017, 3.195], [21, 81.481, 1e-3, -69.452, 5.302], [13, 62.67, 0.045, -50.171, 1.132], [13, 76.789, 0, -54.286, 5.077], [6, 65.475, 0.467, -72.35, 2.927], [15, 59.731, 0, -81.566, 2.295], [7, 77.379, 0.323, -76.649, 0.539], [19, 43.873, 0.036, -78.471, 3.458], [8, 43.31, 0, -58.516, 4.692], [9, 66.632, 0.398, -75.78, 4.078], [11, 60.881, 0, -76.464, 2.163], [0, 65.63, 0.093, -52.493, 1.417], [0, 61.86, 0.878, -55.785, 3.688], [0, 61.053, 0.959, -56.053, 0.763], [7, 60.56, 0.904, -68.4, 4.392], [7, 61.393, 0.837, -68.568, 5.187], [7, 62.206, 0.755, -68.817, 2.51], [7, 62.991, 0.687, -69.143, 3.176], [7, 63.741, 0.612, -69.544, 3.675], [2, 57.774, 0.098, -50.688, 5.134], [2, 58.615, 0.102, -50.566, 3.382], [2, 59.453, 0.091, -50.424, 4.149], [2, 60.288, 0.07, -50.262, 0.088], [2, 61.118, 0.051, -50.08, 3.218], [2, 61.944, 0.036, -49.878, 0.025], [2, 62.764, 9e-3, -49.657, 3.971], [2, 63.579, 1e-3, -49.416, 0.81], [9, 73.722, 0, -52.167, 3.847], [9, 76, 0, -53.3, 3.306], [9, 76.816, 0, -53.537, 4.185], [9, 77.65, 0, -53.701, 5.331], [9, 78.495, 0, -53.79, 5.43], [9, 79.345, 0, -53.803, 1.224], [9, 80.193, 0, -53.74, 0.033], [11, 49.876, 0.186, -64.043, 0.992], [11, 49.205, 0.116, -63.521, 0.019], [11, 48.516, 0.086, -63.024, 3.692], [16, 55.391, 1.168, -63.902, 5.106], [16, 54.633, 1.02, -64.286, 2.475], [16, 49.343, 0.148, -67.009, 0.443], [20, 59.947, 0, -44.301, 0.485], [20, 61.228, 0, -45.418, 0.956], [20, 61.886, 0, -45.956, 5.504], [20, 62.554, 0, -46.482, 1.04], [20, 63.232, 0, -46.994, 3.51], [19, -60.217, 0, 62.67, 3.945], [12, -42.595, 0, 61.063, 3.936], [1, -72.679, 0, 43.287, 0.961], [8, -71.468, 0, 60.657, 6.208], [20, -72.397, 0, 80.604, 2.958], [21, -74.198, 0, 55.192, 1.67], [15, -81.853, 0, 42.076, 0.3], [15, -67.591, 0, 62.755, 2.351], [20, -42.445, 0, 48.367, 1.628], [1, -56.611, 0, 42.25, 0.297], [8, -44.072, 0, 63.735, 3.138], [1, -53.029, 0, 48.871, 0.163], [10, -78.209, 0, 53.563, 4.447], [19, -53.807, 0, 65.497, 0.861], [0, -49.314, 0, 64.759, 3.804], [7, -76.439, 0, 60.895, 4.974], [13, -58.064, 0, 51.736, 1.81], [18, -48.559, 0, 75.079, 0.975], [13, -69.522, 0, 58.314, 0.658], [12, -81.117, 0, 66.095, 3.008], [18, -51.587, 0, 50.502, 1.733], [11, -55.101, 0, 66.932, 1.969], [1, -71.066, 0, 45.201, 1.498], [9, -77.883, 0, 72.868, 1.73], [16, -55.852, 0, 64.927, 2.986], [10, -44.845, 0, 64.163, 4.998], [5, -65.915, 0, 57.099, 3.573], [1, -74.146, 0, 81.979, 3.863], [8, -53.846, 0, 66.595, 1.846], [6, -58.309, 0, 72.199, 4.959], [1, -60.884, 0, 49.81, 5.896], [13, -47.52, 0, 61.565, 6.233], [8, -45.35, 0, 65.582, 2.905], [8, -54.62, 0, 54.724, 6.199], [9, -68.7, 0, 66.472, 1.727], [7, -42.306, 0, 75.383, 3.033], [5, -61.205, 0, 71.605, 2.92], [8, -74.936, 0, 59.34, 3.764], [8, -50.368, 0, 66.412, 4.079], [13, -53.517, 0, 53.665, 5.958], [21, -68.116, 0, 54.832, 5.349], [2, -68.467, 0, 66.267, 2.899], [10, -42.12, 0, 43.086, 1.004], [11, -47.887, 0, 47.991, 4.804], [11, -43.529, 0, 42.074, 1.202], [10, -48.549, 0, 45.138, 0.151], [18, -55.838, 0, 67.225, 5.636], [6, -81.999, 0, 62.51, 3.607], [11, -66.158, 0, 45.918, 2.301], [4, -72.821, 0, 56.23, 2.967], [8, -60.408, 0, 50.055, 1.703], [8, -75.373, 0, 54.621, 1.888], [13, -71.669, 0, 47.86, 6.25], [8, -56.767, 0, 63.385, 5.52], [6, -69.687, 0, 46.174, 5.159], [4, -63.815, 0, 77.081, 1.926], [13, -72.874, 0, 71.607, 0.356], [18, -65.91, 0, 63.707, 2.611], [20, -42.264, 0, 79.691, 2.583], [1, -49.75, 0, 59.003, 2.082], [1, -49.099, 0, 58.457, 4.335], [1, -48.487, 0, 57.867, 0.233], [1, -47.918, 0, 57.235, 3.066], [1, -47.395, 0, 56.565, 0.324], [1, -46.92, 0, 55.86, 2.13], [18, -78.206, 0, 51.313, 2.206], [18, -77.509, 0, 51.8, 0.229], [18, -76.758, 0, 52.199, 1.33], [18, -75.14, 0, 52.708, 0.713], [1, -66.185, 0, 46.836, 3.954], [1, -65.443, 0, 46.421, 4.018], [1, -64.745, 0, 45.936, 1.308], [1, -64.097, 0, 45.386, 3.954], [2, -73.823, 0, 46.326, 4.155], [2, -74.184, 0, 45.556, 1.027], [2, -74.556, 0, 44.792, 4.976], [2, -74.939, 0, 44.033, 3.147], [2, -75.334, 0, 43.28, 1.007], [2, -75.739, 0, 42.533, 5.472], [2, -76.155, 0, 41.792, 5.909], [2, -76.582, 0, 41.057, 5.774], [2, -77.019, 0, 40.328, 4.221], [10, -48.219, 0, 82.315, 3.958], [1, -43.945, 0, 44.306, 5.426], [1, -43.793, 0, 43.47, 1.707], [1, -43.533, 0, 42.661, 2.305], [1, -43.168, 0, 41.893, 4.209], [1, -42.705, 0, 41.18, 3.394], [1, -42.153, 0, 40.534, 2.209], [1, -41.52, 0, 39.967, 0.678], [1, -40.818, 0, 39.487, 5.649], [1, -40.059, 0, 39.105, 5.602], [20, -59.604, 0, 65.195, 5.115], [20, -59.182, 0, 65.933, 1.793], [20, -58.764, 0, 66.673, 5.249], [20, -58.349, 0, 67.415, 3.762], [20, -57.938, 0, 68.16, 1.683], [20, -57.531, 0, 68.906, 3.266], [20, -57.128, 0, 69.654, 4.564], [20, -56.728, 0, 70.404, 5.56], [20, -56.332, 0, 71.156, 1.906], [20, 56.271, 0, 60.249, 2.479], [11, 53.476, 0, 59.402, 6.219], [9, 70.765, 0, 81.638, 4.491], [12, 59.248, 0, 79.457, 2.054], [13, 43.389, 0, 56.953, 2.899], [14, 47.615, 0, 61.922, 1.109], [16, 53.019, 0, 52.145, 4.932], [6, 73.519, 0, 77.253, 0.075], [2, 54.682, 0, 43.171, 2.896], [1, 61.491, 0, 61.903, 4.233], [19, 60.223, 0, 43.204, 2.424], [7, 59.257, 0, 57.066, 3.985], [11, 70.687, 0, 55.005, 4.541], [9, 42.477, 0, 45.833, 5.853], [10, 68.176, 0, 67.696, 0.214], [13, 80.262, 0, 79.47, 4.578], [12, 43.565, 0, 45.541, 2.665], [4, 73.63, 0, 50.622, 0.925], [12, 78.475, 0, 73.977, 3.278], [12, 59.656, 0, 48.795, 0.159], [5, 58.987, 0, 61.947, 3.343], [12, 71.413, 0, 74.615, 0.374], [1, 60.913, 0, 51.142, 5.919], [15, 67.875, 0, 51.838, 4.584], [2, 77.951, 0, 65.148, 4.484], [1, 75.149, 0, 62.34, 5.564], [11, 75.397, 0, 48.33, 2.825], [13, 49.277, 0, 79.482, 3.306], [14, 51.163, 0, 60.45, 3.758], [4, 47.517, 0, 50.931, 4.834], [11, 48.373, 0, 42.126, 0.299], [7, 61.404, 0, 63.481, 1.217], [12, 46.428, 0, 58.667, 0.302], [1, 52.684, 0, 76.978, 6.207], [10, 62.463, 0, 71.596, 2.182], [5, 73.87, 0, 61.39, 1.756], [0, 74.101, 0, 50.667, 5.28], [5, 77.554, 0, 42.545, 2.84], [0, 73.47, 0, 79.885, 4.294], [10, 56.19, 0, 50.619, 2.824], [5, 42.699, 0, 45.083, 4.193], [13, 81.06, 0, 74.243, 0.602], [15, 73.173, 0, 56.725, 0.647], [19, 63.402, 0, 43.07, 5.559], [10, 42.364, 0, 66.333, 5.718], [11, 80.697, 0, 58.727, 2.463], [10, 42.261, 0, 75.493, 1.45], [2, 71.717, 0, 43.54, 4.517], [8, 54.343, 0, 47.552, 2.018], [1, 69.872, 0, 52.887, 1.386], [10, 47.617, 0, 48.218, 4.195], [10, 44.978, 0, 43.257, 4.015], [0, 55.288, 0, 54.183, 1.031], [7, 73.395, 0, 80.266, 3.017], [9, 42.947, 0, 65.818, 5.222], [9, 43.703, 0, 66.206, 2.551], [9, 44.464, 0, 66.584, 2.402], [9, 46.001, 0, 67.311, 6.161], [0, 81.182, 0, 75.675, 2.643], [0, 81.589, 0, 76.421, 2.644], [0, 81.946, 0, 77.193, 1.309], [0, 82.251, 0, 77.986, 1.048], [0, 82.501, 0, 78.798, 3.871], [0, 82.697, 0, 79.626, 6.198], [0, 82.837, 0, 80.464, 2.503], [0, 82.92, 0, 81.31, 4.219], [0, 82.946, 0, 82.16, 1.285], [2, 72.048, 0, 63.266, 5.046], [2, 71.241, 0, 63.535, 1.963], [2, 70.469, 0, 63.889, 6.227], [2, 67.002, 0, 67.511, 1.518], [18, 76.915, 0, 71.478, 3.985], [18, 76.339, 0, 70.854, 4.56], [18, 75.698, 0, 70.295, 6.058], [18, 74.256, 0, 69.4, 4.525], [18, 73.47, 0, 69.074, 6.121], [18, 72.655, 0, 68.835, 5.173], [18, 71.818, 0, 68.685, 3.867], [18, 70.97, 0, 68.627, 2.469], [16, 49.054, 0, 67.22, 0.892], [16, 48.443, 0, 63.887, 2.183], [16, 48.143, 0, 63.091, 2.79], [16, 47.787, 0, 62.32, 4.031], [2, 42.275, 0, 65.503, 4.369], [8, 81.293, 0, 76.906, 4.368], [8, 82.631, 0, 77.95, 3.19], [8, 83.376, 0, 78.36, 0.552], [8, 84.16, 0, 78.688, 0.124], [8, 84.974, 0, 78.932, 5.697], [8, 85.81, 0, 79.087, 3.801], [8, 86.657, 0, 79.153, 3.714], [8, 87.507, 0, 79.129, 4.077], [119, 93, 0, 0, 5.466], [76, 93, 0, 9.159, 4.831], [141, 93, 0, 18.498, 0.81], [112, 93, 0, 28.21, 0.501], [119, 93, 0, 38.521, 0.427], [76, 93, 0, 49.708, 4.662], [96, 93, 0, 62.138, 2.257], [86, 93, 0, 76.32, 0.976], [119, 90.266, -0.023, 90.261, 4.491], [76, 76.327, 0, 93, 4.882], [96, 62.145, 0, 93, 2.266], [112, 49.713, 0, 93, 1.468], [119, 38.526, 0, 93, 5.616], [76, 28.215, 0, 93, 3.238], [99, 18.503, 0, 93, 0.026], [86, 9.164, 0, 93, 6.279], [119, 4e-3, 0, 93, 3.185], [76, -9.155, 0, 93, 5.341], [141, -18.494, 0, 93, 0.249], [86, -28.206, 0, 93, 4.251], [119, -38.516, 0, 93, 0.552], [76, -49.702, 0, 93, 2.824], [96, -62.132, 0, 93, 2.705], [112, -76.313, 0, 93, 1.612], [119, -90.257, -0.038, 90.27, 2.096], [76, -93, 0, 76.334, 5.598], [101, -93, 0, 62.151, 5.058], [115, -93, 0, 49.719, 4.678], [119, -93, 0, 38.531, 0.413], [76, -93, 0, 28.22, 2.304], [96, -93, 0, 18.507, 4.701], [112, -93, 0, 9.168, 4.534], [119, -93, 0, 9e-3, 4.308], [76, -93, 0, -9.151, 2.846], [99, -93, 0, -18.489, 0.683], [112, -93, 0, -28.201, 5.382], [119, -93, 0, -38.511, 1.141], [76, -93, 0, -49.697, 3.381], [99, -93, 0, -62.126, 4.817], [86, -93, 0, -76.306, 0.989], [119, -90.274, -0.023, -90.253, 2.76], [76, -76.342, 0, -93, 5.529], [141, -62.157, 0, -93, 0.607], [112, -49.724, 0, -93, 6.274], [119, -38.536, 0, -93, 3.38], [76, -28.224, 0, -93, 3.08], [141, -18.512, 0, -93, 6.159], [112, -9.172, 0, -93, 4.598], [119, -0.013, 0, -93, 3.915], [76, 9.146, 0, -93, 1.641], [141, 18.485, 0, -93, 0.254], [115, 28.196, 0, -93, 2.751], [119, 38.505, 0, -93, 1.186], [76, 49.691, 0, -93, 3.564], [99, 62.12, 0, -93, 3.917], [115, 76.298, 0, -93, 4.173], [119, 90.249, -0.038, -90.278, 6.064], [76, 93, 0, -76.349, 4.847], [96, 93, 0, -62.163, 2.147], [86, 93, 0, -49.73, 2.237], [76, 93, 0, -28.229, 5.436], [99, 93, 0, -18.516, 0.894], [86, 93, 0, -9.177, 5.917], [5, 26.973, -0.066, -97.316, 6.16], [5, 62.149, 0, -90.125, 0.197], [36, 81.441, 0, -93.425, 5.292], [19, -64.244, 0, -96.084, 4.92], [18, -28.833, 0, -92.541, 1.661], [18, 64.372, 0, -93.597, 2.007], [44, -55.321, 0, -90.826, 6.257], [18, -3.535, -0.069, -97.364, 0.363], [5, 16.661, 0, -92.97, 0.341], [19, 22.551, 0, -94.771, 4.222], [5, -42.746, 0, -92.29, 5.766], [22, 86.169, -0.209, -95.607, 1.762], [22, 85.569, -0.159, -95.528, 5.666], [23, 78.212, -0.15, -97.94, 6.245], [18, 46.459, -0.08, -97.556, 5.318], [23, 15.791, -0.052, -97.08, 4.657], [5, -50.617, 0, -93.699, 4.919], [23, 42.582, 0, -92.925, 3.998], [5, 69.419, -0.025, -96.616, 2.201], [5, -4.164, 0, -94.953, 4.391], [36, 91.878, -0.542, -93.453, 3.536], [44, 78.05, 0, -91.638, 1.552], [18, -80.806, -0.094, -96.918, 2.943], [22, -36.552, 0, -95.443, 1.993], [36, 50.955, 0, -95.199, 3.113], [5, 73.459, -0.027, -96.645, 4.645], [19, 41.492, 0, -91.363, 1.942], [5, 25.572, 0, -94.551, 1.106], [18, 35.233, -0.09, -97.724, 5.408], [23, 39.765, 0, -95.615, 4.205], [23, -59.087, 0, -94.171, 4.935], [18, 14.852, 0, -90.801, 3.028], [22, 43.984, 0, -91.838, 0.093], [22, -70.577, -0.065, -97.3, 3.447], [18, 59.439, -0.055, -97.124, 1.56], [18, -39.956, -0.019, -96.516, 5.395], [44, 10.124, 0, -92.429, 4.788], [19, 35.421, 0, -93.727, 1.998], [36, 81.052, -0.01, -96.073, 1.887], [19, -72.961, -0.076, -97.475, 3.863], [19, -7.39, 0, -90.85, 5.09], [19, -89.323, -0.207, -93.688, 1.906], [44, 79.066, -1e-3, -95.276, 3.529], [36, 23.972, 0, -94.892, 3.848], [22, -34.748, -0.017, -96.493, 1.673], [18, 43.844, 0, -94.7, 2.198], [22, -30.526, 0, -90.442, 3.182], [44, -77.725, 0, -93.239, 0.256], [18, 9.53, -0.026, -96.636, 5.439], [23, -83.659, -0.399, -97.975, 1.177], [23, -32.817, -0.033, -96.754, 5.545], [44, -73.137, 0, -92.806, 4.863], [23, 26.878, 0, -92.25, 3.953], [44, 46.188, 0, -93.1, 9e-3], [36, 45.319, -0.038, -96.832, 1.676], [19, 26.501, -0.064, -97.271, 4.236], [44, 37.934, 0, -90.258, 0.838], [23, 56.467, 0, -92.991, 1.619], [23, 54.927, 0, -92.246, 3.252], [22, 72.266, 0, -90.568, 2.565], [18, -74.103, 0, -96.144, 2.438], [5, 24.012, 0, -91.71, 1.046], [44, -70.365, 0, -90.701, 3.202], [23, -42.382, 0, -91.563, 4.64], [36, -52.075, 0, -94.544, 4.772], [36, -68.59, 0, -94.146, 2.268], [23, -44.249, -0.069, -97.36, 1.002], [22, -43.886, -4e-3, -96.262, 5.96], [22, 4.31, 0, -91.657, 5.751], [19, -34.772, 0, -94.85, 2.699], [22, 50.771, 0, -91.13, 1.818], [19, 71.975, 0, -95.634, 4.524], [5, 55.729, 0, -93.072, 0.987], [5, 63.606, -0.067, -97.33, 0.999], [19, 4.051, -0.036, -96.812, 0.464], [19, -27.582, 0, -92.49, 2.127], [36, 57.301, 0, -93.753, 2.354], [44, 22.217, 0, -96.177, 2.894], [5, 18.281, -0.082, -97.584, 1.572], [5, -18.374, -0.051, -97.059, 1.205], [44, 60.596, -0.01, -96.363, 3.552], [19, 38.4, -0.105, -97.963, 3.039], [44, -63.153, 0, -95.019, 4.977], [22, -54.328, 0, -95.194, 5.086], [19, -53.857, 0, -93.68, 0.523], [36, 0.447, -0.055, -97.136, 1.473], [22, 84.781, -0.017, -93.805, 0.637], [44, 85.438, -9e-3, -93.708, 3.323], [44, 28.454, -0.074, -97.449, 0.416], [18, -31.594, 0, -95.742, 4.198], [5, 78.529, -0.074, -96.83, 4.444], [18, 30.462, 0, -93.527, 5.613], [19, -7.446, 0, -95.575, 0.106], [44, 83.433, 0, -93.378, 1.779], [22, -43.19, -0.077, -97.507, 3.83], [36, -52.204, 0, -95.315, 2.731], [36, 76.533, 0, -95.355, 4.131], [22, -6.308, 0, -91.404, 1.402], [5, 59.88, 0, -92.247, 0.938], [44, -82.02, -3e-3, -94.91, 0.102], [36, 84.561, 0, -90.184, 2.604], [23, 74.096, 0, -93.748, 3.206], [23, 26.23, 0, -92.862, 2.253], [5, -60.015, 0, -95.128, 5.877], [5, -79.257, -0.057, -96.89, 3.981], [5, -90.751, -0.588, -94.673, 3.946], [22, -30.867, 0, -96.005, 2.824], [23, -45.962, 0, -92.337, 5.511], [44, -67.334, 0, -94.017, 0.049], [22, -55.993, 0, -90.964, 3.963], [36, -58.2, 0, -90.88, 4.642], [5, -13.716, 0, -95.921, 6.157], [44, 8.388, 0, -95.503, 4.581], [44, -23.358, 0, -90.262, 6.067], [23, 87.166, -0.269, -94.942, 5.198], [36, 61.837, 0, -95.728, 3.069], [23, 85.244, 0, -91.226, 5.38], [44, -16.446, -0.101, -97.902, 2.899], [36, 7.627, 0, -95.831, 5.854], [22, -40.257, 0, 90.026, 5.599], [18, 37.981, -0.058, 97.179, 5.859], [44, 12.13, 0, 92.397, 2.861], [36, 11.631, 0, 94.339, 0.597], [22, -74.416, 0, 90.907, 4.589], [36, -17.765, 0, 94.676, 5.365], [44, 21.454, 0, 92.069, 4.366], [5, -3.224, 0, 95.945, 1.158], [19, 70.016, 0, 95.137, 4.966], [22, 33.696, 0, 95.632, 2.72], [44, 58.081, 0, 93.605, 3.508], [18, 24.334, 0, 91.468, 0.518], [36, 63.686, 0, 91.683, 0.068], [18, -69.38, 0, 91.145, 0.452], [22, -86.579, -0.244, 95.446, 4.316], [19, -20.25, 0, 93.722, 4.331], [19, -66.461, 0, 92.997, 4.775], [44, 5.474, 0, 94.314, 5.986], [44, 60.816, 0, 95.576, 5.933], [22, 17.012, -0.102, 97.916, 0.684], [22, 69.697, 0, 90.367, 3.311], [19, 17.978, 0, 94.153, 0.173], [44, -34.292, 0, 95.446, 6.121], [22, 26.073, 0, 90.047, 2.279], [44, 14.251, -0.026, 96.635, 4.48], [18, 2.001, 0, 95.059, 4.52], [19, 51.806, -0.04, 96.879, 3.514], [44, 2.223, -0.101, 97.911, 5.303], [44, 24.405, 0, 90.583, 2.911], [5, 42.428, 0, 91.342, 6.235], [36, -64.357, 0, 91.718, 2.48], [5, -29.508, 0, 96.133, 2.515], [22, -68.849, 0, 94.906, 4.542], [22, 7.292, -0.069, 97.357, 1.648], [19, 73.871, 0, 94.625, 4.262], [19, 65.354, 0, 90.169, 1.145], [19, -67.894, 0, 94.83, 2.608], [5, -83.77, -0.089, 96.204, 3.888], [36, 7.818, 0, 93.741, 5.133], [36, 53.061, 0, 91.096, 0.61], [22, 55.468, 0, 90.312, 0.073], [19, 53.675, 0, 93.559, 5.471], [18, 12.39, 0, 91.989, 4.41], [22, -78.56, 0, 96.022, 4.731], [36, -36.033, 0, 95.271, 5.886], [5, 35.464, 0, 92.284, 2.442], [18, -21.423, 0, 90.371, 3.998], [22, 51.003, -0.058, 97.18, 1.494], [19, 20.213, 0, 95.5, 0.402], [5, 14.935, -0.074, 97.452, 4.187], [5, 10.398, 0, 96.064, 5.989], [5, -78.471, 0, 90.137, 2.318], [36, -13.825, 0, 94.543, 6.16], [5, -67.589, 0, 93.681, 0.303], [19, -56.412, 0, 93.669, 2.573], [22, -34.999, -0.047, 96.998, 4.436], [22, -39.231, 0, 90.069, 1.35], [19, -89.274, -0.443, 94.821, 3.548], [22, 25.13, 0, 92.068, 2.119], [22, 69.617, 0, 94.528, 3.324], [36, -10.754, 0, 92.15, 5.953], [18, -71.349, 0, 93.063, 3.514], [36, -56.514, 0, 92.116, 5.303], [18, 73.253, -0.042, 96.915, 0.385], [18, 34.361, 0, 95.266, 3.709], [44, -4.714, -0.054, 97.113, 3.808], [22, 49.373, 0, 90.506, 5.353], [5, 54.779, 0, 94.061, 5.567], [19, 10.972, 0, 93.82, 3.995], [44, 64.518, 0, 90.874, 5.593], [44, 57.981, 0, 94.32, 0.694], [18, 20.239, 0, 90.368, 3.095], [18, 70.137, 0, 90.263, 4.369], [22, 27.986, -0.073, 97.439, 3.49], [44, 93.584, -0.628, 92.239, 0.534], [36, 41.717, 0, 91.719, 2.062], [5, -36.364, 0, 90.582, 3.035], [22, 49.285, 0, 90.083, 2.936], [44, 25.429, 0, 90.116, 1.527], [44, 2.953, -0.057, 97.161, 5.289], [22, 29.472, 0, 92.718, 3.147], [5, -67.91, 0, 91.005, 2.601], [5, -12.545, 0, 91.256, 5.176], [44, -74.578, 0, 92.346, 1.195], [44, 86.972, -7e-3, 92.628, 1.273], [22, 64.76, 0, 91.614, 4.912], [19, -2.413, -0.01, 96.374, 1.863], [5, -96.558, -0.021, -69.12, 4.018], [19, -94.861, 0, 57.46, 4.715], [5, -97.589, -0.082, 24.668, 5.766], [4, -91.115, 0, 14.346, 2.635], [5, -97.275, -0.064, 17.946, 2.627], [13, -91.583, 0, 11.454, 5.421], [13, -92.3, 0, -23.048, 0.535], [13, -92.404, 0, -74.305, 4.142], [13, -96.919, -0.252, -84.329, 5.106], [18, -90.037, 0, 47.621, 2.494], [5, -95.776, 0, -40.265, 1.769], [19, -93.514, 0, -43.107, 1.713], [18, -91.559, 0, -25.404, 3.85], [4, -92.455, 0, 42.323, 0.934], [5, -95.622, 0, 57.281, 2.955], [13, -97.14, -0.056, 36.721, 2.635], [4, -97.721, -0.094, 74.696, 1.92], [5, -96.357, -9e-3, -25.337, 4.876], [5, -97.982, -0.106, -42.135, 0.368], [19, -96.979, -0.046, 16.748, 1.544], [13, -92.118, 0, -53.613, 2.343], [4, -95.958, 0, -53.177, 4.129], [18, -94.68, 0, -21.239, 0.58], [13, -91.234, 0, 35.979, 6.164], [18, -93.223, 0, 29.299, 5.852], [19, -97.171, -0.058, -26.891, 4.26], [18, -97.486, -0.076, 36.976, 5.758], [19, -92.498, 0, 12.425, 1.059], [4, -96.144, 0, -5.25, 0.414], [5, -90.218, 0, -68.547, 3.485], [19, -95.869, -0.458, 88.19, 4.103], [5, -91.186, 0, 67.383, 4.11], [13, -93.314, 0, 26.121, 0.087], [5, -91.847, 0, -45.353, 2.385], [18, -90.16, 0, 10.636, 2.716], [5, -91.615, 0, -10.232, 5.33], [5, -94.528, 0, 3.786, 2.477], [13, -97.923, -0.102, 54.423, 2.681], [5, -97.67, -0.62, -86.351, 4.148], [13, -96.394, -0.011, 53.144, 6.168], [4, -95.452, 0, -40.955, 1.289], [18, -90.073, 0, -1.976, 1.321], [5, -93.853, 0, 35.878, 0.976], [4, -90.913, 0, 74.55, 4.555], [13, -94.261, 0, -33.769, 4.202], [4, -93.869, 0, -80.502, 2.608], [4, -90.389, 0, 82.556, 3.312], [4, -96.753, -0.033, 7.844, 0.145], [4, -94.132, 0, 15.072, 2.64], [18, -93.021, 0, -46.296, 1.176], [18, -92.863, 0, -13.384, 2.318], [5, -97.312, -0.066, 71.924, 5.904], [19, -95.444, 0, -41.919, 0.866], [4, -90.797, 0, -30.959, 4.048], [18, -90.05, 0, 59.401, 2.707], [19, -96.226, -2e-3, -37.97, 3.078], [5, -97.266, -0.24, -83.155, 4.601], [4, -94.99, 0, 27.839, 5.635], [5, -91.054, 0, 4.96, 4.874], [4, -91.215, 0, -43.189, 3.34], [19, -95.956, -7e-3, 80.896, 5.271], [19, -92.293, 0, 76.355, 4.678], [19, -97.483, -0.679, 86.866, 5.745], [4, -97.224, -0.061, -35.876, 3.01], [19, -92.228, 0, 56.973, 4.813], [13, -94.183, 0, -21.103, 5.636], [4, -94.107, 0, 64.592, 4.235], [13, -94.222, -0.182, 88.183, 4.928], [13, -96.92, -0.043, 31.035, 3.615], [18, -94.208, 0, -6.594, 3.129], [18, -94.104, 0, 27.964, 1.554], [13, -95.387, 0, 16.205, 4.304], [5, -94.656, 0, 31.807, 5.566], [5, -95.145, 0, 72.746, 5.21], [4, -97.945, -0.161, -79.306, 4.514], [13, -94.093, 0, 55.4, 0.119], [4, -95.837, 0, -49.8, 2.81], [5, -96.231, -2e-3, 66.669, 3.631], [19, -96.264, -4e-3, -17.245, 3.074], [5, -91.98, 0, 9.552, 2.089], [16, 90.912, 0, 81.53, 5.774], [16, 94.3, 0, -27.543, 5.216], [18, 95.114, 0, -49.194, 0.918], [16, 96.897, -0.041, -22.041, 0.742], [16, 90.657, 0, 51.4, 2.474], [4, 90.895, 0, 57.257, 1.259], [16, 95.275, 0, -75.213, 1.262], [5, 90.45, 0, 85.298, 1.377], [5, 96.263, -4e-3, -30.886, 3.049], [16, 97.544, -0.08, -42.971, 2.794], [4, 92.833, 0, 6.725, 4.005], [16, 90.967, 0, -75.651, 3.925], [18, 91.802, 0, 81.491, 5.415], [16, 97.906, -0.101, 30.263, 4.532], [19, 91.095, 0, -26.244, 0.283], [16, 91.776, 0, 66.931, 5.876], [19, 97.211, -0.06, -14.965, 2.382], [19, 92.443, 0, 48.283, 0.148], [4, 96.07, 0, 41.087, 0.991], [18, 92.553, 0, 43.436, 4.815], [5, 96.416, -0.013, 34.011, 4.413], [19, 96.463, -0.016, 3.53, 5.058], [19, 91.405, 0, 9.615, 2.577], [18, 96.549, -0.021, -63.655, 1.595], [5, 96.87, -0.04, 29.488, 1.838], [19, 94.646, 0, -26.134, 0.127], [19, 93.05, 0, -55.416, 2.958], [4, 96.85, -0.039, -41.722, 4.215], [18, 91.251, 0, 45.875, 4.49], [18, 96.71, -0.132, -82.606, 1.542], [19, 97.046, -0.05, 59.985, 5.599], [19, 92.652, 0, 26.192, 1.298], [16, 93.093, 0, 70.159, 1.26], [4, 97.435, -0.073, 2.444, 2.212], [5, 94.811, 0, -8.168, 4.205], [4, 93.522, 0, -68.224, 6.061], [5, 92.549, 0, 12.292, 1.959], [19, 91.091, 0, -48.17, 3.598], [5, 90.358, 0, -10.073, 5.921], [4, 90.77, 0, -47.651, 2.639], [5, 94.533, 0, -78.25, 2.71], [5, 97.509, -0.078, 67.046, 2.915], [5, 93.228, 0, 42.244, 1.42], [19, 95.245, 0, -18.874, 3.389], [19, 95.747, 0, -67.315, 0.83], [4, 96.664, -0.028, 20.399, 3.142], [18, 93.772, -3e-3, -81.509, 4.981], [5, 91.646, 0, 35.708, 1.16], [4, 95.034, 0, -13.778, 3.688], [16, 90.734, 0, -81.464, 0.474], [19, 96.255, -3e-3, 13.596, 0.873], [18, 95.846, 0, -70.069, 4.883], [16, 90.502, 0, -35.053, 0.057], [5, 96.493, -0.018, 76.285, 5.588], [4, 93.031, 0, 33.254, 0.48], [16, 94.101, 0, -55.664, 4.468], [5, 91.952, 0, -64.632, 4.114], [5, 97.009, -0.048, 8.688, 4.012], [5, 93.756, 0, 33.179, 1.363], [4, 97.538, -0.079, -71.678, 6.214], [5, 94.872, 0, -36.135, 1.966], [16, 97.405, -0.071, 33.919, 1.226], [16, 97.28, -0.064, -45.102, 5.881], [16, 96.768, -0.034, 18.796, 0.182], [19, 97.657, -0.086, 23.255, 0.939], [18, 95.336, 0, -8.963, 2.085], [18, 96.094, 0, -28.193, 4.047], [18, 95.073, 0, 48.028, 0.473], [4, 96.842, -0.438, 86.433, 1.98], [19, 90.387, 0, -49.333, 6.17], [5, 90.704, 0, -78.351, 3.442], [19, 96.703, -0.03, 32.049, 4.422], [18, 95.313, 0, 28.815, 3.586], [5, 95.979, 0, -22.182, 4.567], [5, 97.35, -0.068, -16.584, 2.559], [19, 90.792, 0, -75.471, 3.383], [19, 92.869, 0, 26.051, 0.675], [18, 95.129, 0, -3.023, 5.318], [16, 91.192, 0, 81.707, 5.6], [5, 93.291, 0, 12.056, 2.301], [121, -34, 0, -34, 0, -1, [0, 0, 1, 5.5]], [134, 34, 0, 6.8, 0, -1, [0, 0, 2, 5.5]], [122, -13.6, 0, 34, 0, -1, [0, 0, 3, 5.5]], [127, -34, 0, 0, 0, -1, [0, 0, 0, 5.5]], [130, 17, 0, 85, 0, -1, [0, 1, 1, 5.5]], [126, -85, 0, 0, 0, -1, [0, 1, 2, 5.5]], [135, -17, 0, -85, 0, -1, [0, 1, 3, 5.5]], [120, 85, 0, -34, 0, -1, [0, 1, 0, 5.5]]], "M": [451, 452, 453, 454, 455, 456, 457, 458, 459, 460, 461, 462, 463, 464, 465, 466, 467, 468, 469, 470, 471, 472, 473, 474, 475, 694, 695, 696, 697, 698, 699, 700, 701, 702, 703, 704, 705, 706, 707, 708, 709, 984, 985, 986, 987, 988, 989, 990, 991, 992, 993, 994, 1258, 1259, 1260, 1261, 1262, 1263, 1264, 1265, 1266, 1267, 1268, 1269, 1270, 1438, 1439, 1440, 1441, 1442, 1443, 1444, 1445, 1446, 1447, 1535, 1536, 1537, 1538, 1539, 1540, 1541, 1542, 1543, 1544, 1545, 1546, 1547, 1548, 1549, 1550, 1551, 1552, 1553, 1554, 1555, 1556, 1557, 1558, 1559, 1560, 1561, 1562, 1830, 1831, 1832, 1833, 1834, 1835, 1836, 2066, 2067, 2068, 2069, 2070, 2071, 2072, 2073, 2074, 2075, 2076, 2077, 2078, 2079, 2245, 2246, 2247, 2248, 2249, 2250, 4218, 4219, 4220, 4221, 4222, 4223, 4224, 4225], "L": [[[-34, -34], [34, -34], [34, 34], [-34, 34]], [[85, 85], [-85, 85], [-85, -85], [85, -85]]], "P": [[-9, 18, 1], [11, -17, 1], [-9, -54, 1.3], [-14, 64, 1.5], [20, 62, 1.2]], "B": [[0, 13], [0, -13], [-20, 0], [20, 0], [4, -62], [-26, -48], [-14, 58], [22, 72], [-60, -12], [-60, 12], [62, 10], [62, -16], [-60, -56], [62, -58], [-62, 62], [62, 66], [36, 0], [-36, 0], [0, 36], [0, -36], [36, 62], [-36, 62], [36, -62], [-36, -62], [88, 0], [-88, 0], [0, 88], [0, -88]] };

// ../game/js/world.js
var TI = {};
TYPES.forEach((t, i) => {
  TI[t.id] = i;
  t.i = i;
});
var LAND = 104;
var CELL = 6;
var GN = 46;
var GO = -GN * CELL / 2;
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = a + 1831565813 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
var sm = (a, b, x) => {
  x = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return x * x * (3 - 2 * x);
};
function coast(x, z) {
  const r = 30, qx = Math.abs(x) - (LAND - r), qz = Math.abs(z) - (LAND - r);
  return Math.hypot(Math.max(qx, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qz), 0) - r;
}
var bump = (x, z, cx, cz, r, h) => {
  const d = Math.hypot(x - cx, z - cz) / r;
  return d < 1 ? h * (0.5 + 0.5 * Math.cos(Math.PI * d)) : 0;
};
function raw(x, z) {
  let h = -3.4 * sm(-7, 7, coast(x, z));
  h += bump(x, z, 4, -62, 19, 6.5) + bump(x, z, -15, -70, 11, 2.4);
  h += bump(x, z, 60, -62, 13, 1.8) + bump(x, z, 72, -72, 9, 2.2) + bump(x, z, 50, -74, 8, 1.5);
  h += bump(x, z, -62, -58, 15, 1.1);
  h -= bump(x, z, -14, 64, 11, 2.3);
  h += bump(x, z, 17, 68, 8, 2);
  return h;
}
var HN = 104;
var HS = 2.6;
var HO = -HN * HS / 2;
var H = new Float32Array((HN + 1) * (HN + 1));
for (let j = 0; j <= HN; j++) for (let i = 0; i <= HN; i++) H[j * (HN + 1) + i] = raw(HO + i * HS, HO + j * HS);
function height(x, z) {
  let u = (x - HO) / HS, v = (z - HO) / HS;
  u = Math.min(HN - 1e-3, Math.max(0, u));
  v = Math.min(HN - 1e-3, Math.max(0, v));
  const i = u | 0, j = v | 0, f = u - i, g = v - j, k = j * (HN + 1) + i, a = H[k], b = H[k + 1], c = H[k + HN + 1], d = H[k + HN + 2];
  return f + g < 1 ? a + (b - a) * f + (c - a) * g : d + (c - d) * (1 - f) + (b - d) * (1 - g);
}
function makeWorld() {
  const items = [], movers = [], grid = Array.from({ length: GN * GN }, () => []);
  for (const a of TOWN.I) {
    const t = TYPES[a[0]], it2 = { i: items.length, t: a[0], x: a[1], y: a[2], z: a[3], yaw: a[4], s: t.s, hx: t.d[0] / 2, hy: t.d[1] / 2, hz: t.d[2] / 2, alive: true, back: 0, born: -9, wob: 0, kids: null, mv: null };
    if (a.length > 5 && a[5] >= 0) it2.par = a[5];
    const m = a[6];
    if (m) it2.mv = m[0] === 0 ? { kind: "car", L: TOWN.L[m[1]], n: m[2], sp: m[3], ph: 0, pan: 0, hx: it2.x, hz: it2.z } : { kind: m[0] === 1 ? "walk" : "hop", x0: m[1], x1: m[2], z0: m[3], z1: m[4], tx: it2.x, tz: it2.z, w: m[5], ph: m[6], sp: m[7], pan: 0, hx: it2.x, hz: it2.z };
    items.push(it2);
  }
  for (const it2 of items) if (it2.par != null) {
    const p = items[it2.par];
    (p.kids || (p.kids = [])).push(it2.i);
  }
  for (const i of TOWN.M) movers.push(items[i]);
  for (const it2 of items) {
    if (it2.mv) continue;
    const e = Math.hypot(it2.hx, it2.hz), x0 = cl(it2.x - e), x1 = cl(it2.x + e), z0 = cl(it2.z - e), z1 = cl(it2.z + e);
    for (let j = z0; j <= z1; j++) for (let i = x0; i <= x1; i++) grid[j * GN + i].push(it2.i);
  }
  return { items, movers, grid, pads: TOWN.P.map(([x, z, p]) => ({ x, z, y: height(x, z), p })), boxes: TOWN.B.map(([x, z]) => ({ x, z, y: height(x, z), on: true, back: 0 })) };
}
var cl = (v) => Math.min(GN - 1, Math.max(0, Math.floor((v - GO) / CELL)));

// ../game/js/sim.js
var STICK = 0.55;
var EAT = 1.05;
var BEAT = 1.14;
var TINY = 0.32;
var START = 0.5;
var MAXD = 18;
var SPD = 5.6;
var POW = {
  magnet: { name: "Magnet", t: [7, 9, 11], txt: "Pulls in everything you can stick" },
  rocket: { name: "Rocket", t: [3.5, 4.3, 5], txt: "Huge speed and smashes bigger things" },
  giant: { name: "Giant gum", t: [8, 10, 12], txt: "You count as 35% bigger" },
  shield: { name: "Bubble", t: [8, 10, 12], txt: "Nobody can eat you" },
  freeze: { name: "Freeze", t: [4, 5, 6], txt: "Slows every rival near you" },
  double: { name: "Double glue", t: [10, 13, 16], txt: "You grow twice as fast" }
};
var hyp = Math.hypot;
var min = Math.min;
var max = Math.max;
var cos = Math.cos;
var sin = Math.sin;
var PI = Math.PI;
var clamp = (v, a, b) => v < a ? a : v > b ? b : v;
var points = (s) => Math.round(5 + 5 * Math.sqrt(s));
var NAMES = ["Marco22", "Lena", "Tomas_P", "BigTuna", "Kev", "sofia.m", "Jonas", "noodle.boy", "Mila", "Dani77", "Priya", "Oskar", "lucy_lu", "Mateo", "Ravi", "Hannah", "ben10k", "Yuki", "Carlos", "Emmy", "Nico", "Zoe_x", "Pedro", "Amira", "Leo.K", "jess", "Finn", "MrWaffle", "Ines", "Tariq", "Kaya", "Owen99", "Bia", "Lukas", "Chloe", "rui_g", "Anton", "mia.w", "Diego", "Sam", "Elif", "Noah", "Karim", "Rosie", "Theo", "Joao7", "Nadia", "Max_V", "Freya", "Hugo", "Lily", "Viktor", "tessa", "Omar", "Clara", "Jay", "Ivo", "Maya", "Pablo", "Ana.R", "Erik", "Gabi", "Santi", "Ruby", "Milo", "Kiko"];
function spin(o, ax, ay, az, ang) {
  const s = sin(ang / 2), w = cos(ang / 2), x = ax * s, y = ay * s, z = az * s, { qx, qy, qz, qw } = o;
  o.qx = w * qx + x * qw + y * qz - z * qy;
  o.qy = w * qy - x * qz + y * qw + z * qx;
  o.qz = w * qz + x * qy - y * qx + z * qw;
  o.qw = w * qw - x * qx - y * qy - z * qz;
  const l = 1 / hyp(o.qx, o.qy, o.qz, o.qw);
  o.qx *= l;
  o.qy *= l;
  o.qz *= l;
  o.qw *= l;
}
function rot(q, x, y, z, o, inv) {
  const s = inv ? -1 : 1, a = q.qx * s, b = q.qy * s, c = q.qz * s, w = q.qw, tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
  o[0] = x + w * tx + b * tz - c * ty;
  o[1] = y + w * ty + c * tx - a * tz;
  o[2] = z + w * tz + a * ty - b * tx;
  return o;
}
var seedR = Date.now() % 1e9;
var setSeed = (v) => {
  seedR = v;
};
var V = [0, 0, 0];
var U = [0, 0, 0];
var Sim = class {
  constructor(seed = 7) {
    this.seed = seed;
    this.reset();
  }
  reset() {
    this.w = makeWorld(this.seed);
    this.items = this.w.items;
    this.balls = [];
    this.loose = [];
    this.ev = [];
    this.t = 0;
    this.time = 600;
    this.phase = "menu";
    this.stamp = new Int32Array(this.items.length);
    this.sn = 0;
    this.rush = false;
    this.growK = 1;
    this.R = rng(seedR++);
    this.net = null;
    this.lid = 0;
    this.src = -1;
  }
  emit(k, o) {
    if (this.ev.length < 400) this.ev.push(Object.assign({ k }, o));
  }
  addBall(o) {
    const b = Object.assign({ i: this.balls.length, bot: true, name: "Bot", x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, D: START, R: START / 2, qx: 0, qy: 0, qz: 0, qw: 1, ix: 0, iz: 0, ground: true, score: 0, best: 0, flow: 0, flowT: 0, combo: 0, dashT: 0, dashCd: 0, jumpCd: 0, lift: 0, lump: 0, ox: 0, oz: 0, stuck: [], alive: true, dead: 0, prot: 0, boost: 0, lostD: 0, pow: null, powT: 0, slot: null, slow: 0, eats: 0, deaths: 0, picked: 0, stealCd: 0, ai: null, hist: null, own: ["magnet", "rocket", "giant"], lvl: {}, face: 0, squash: 0, maxD: START }, o);
    b.face = this.R() * 6.28;
    if (b.bot) b.ai = { t: 0, tx: 0, tz: 0, tar: null, mode: "loot", skill: 0.55 + this.R() * 0.45, nerve: this.R(), stuck: 0, av: 0, turn: 0 };
    this.balls.push(b);
    this.spawn(b, START);
    return b;
  }
  start(opts) {
    this.reset();
    this.time = opts.minutes * 60;
    this.total = this.time;
    this.growK = opts.minutes <= 5 ? 1.55 : opts.minutes <= 3 ? 2 : 1;
    this.phase = "count";
    this.count = 3.2;
    this.me = opts.player ? this.addBall(Object.assign({ bot: false }, opts.player)) : null;
    const n = [...NAMES].sort(() => this.R() - 0.5);
    if (this.me) {
      const m = this.me, F2 = ["donut", "apple", "can", "cupcake", "orange", "burger", "fries", "coffee"];
      for (let i = 0; i < 14; i++) {
        const q = 2 + i * 0.85, a = m.face + Math.sin(i * 0.3) * 0.05, x = m.x + sin(a) * q, z = m.z + cos(a) * q;
        if (coast(x, z) < -4 && !this.solid(x, z)) {
          this.drop(TI[F2[i % 8]], x, height(x, z) + 0.3 + i * 0.12, z, 0, 0, 0);
          this.loose[this.loose.length - 1].life = 40;
        }
      }
    }
    for (let i = 0; i < opts.bots; i++) this.addBall(Object.assign({ name: n[i % n.length] }, opts.looks ? opts.looks(i) : {}));
  }
  setD(b, D) {
    b.D = clamp(D, START * 0.8, MAXD);
    b.R = b.D / 2;
    if (b.D > b.maxD) b.maxD = b.D;
  }
  spawn(b, D) {
    let best = null, bs = -1;
    for (let k = 0; k < 26; k++) {
      const s = [[0, 10, 20], [0, -62, 24], [0, 62, 24], [-60, 0, 16], [62, 0, 14], [-60, -58, 16], [62, -60, 16], [-62, 62, 18], [62, 62, 16]][this.R() * 9 | 0], a = this.R() * 6.28, q = Math.sqrt(this.R()) * s[2], x = s[0] + cos(a) * q, z = s[1] + sin(a) * q;
      let d = 60;
      for (const o of this.balls) if (o !== b && o.alive) d = min(d, hyp(o.x - x, o.z - z) - o.D * 2);
      if (this.hit(x, z, D)) d -= 80;
      let n = 0;
      this.near(x, z, 6, (it2) => {
        if (it2.s < D * STICK && it2.par == null && hyp(it2.x - x, it2.z - z) < 7) n++;
      });
      d = min(d, 32) + min(26, n) * (b.bot ? 0.5 : 1.6);
      if (d > bs) {
        bs = d;
        best = [x, z];
      }
    }
    if (b.up) D += 0.02 * (b.up.start || 0);
    this.setD(b, D);
    b.x = best[0];
    b.z = best[1];
    let nd = 1e9;
    this.near(b.x, b.z, 8, (it2) => {
      if (it2.s < D * STICK && it2.par == null) {
        const q = hyp(it2.x - b.x, it2.z - b.z);
        if (q < nd && q > 1) {
          nd = q;
          b.face = Math.atan2(it2.x - b.x, it2.z - b.z);
        }
      }
    });
    b.y = height(b.x, b.z) + b.R + 1.2;
    b.vx = b.vy = b.vz = 0;
    b.alive = true;
    b.prot = b.bot ? 2 : 3.5;
    b.stuck.length = 0;
    this.net && this.net.push([6, b.i]);
    b.flow = 0;
    b.combo = 0;
    b.lift = b.lump = 0;
    b.pow = null;
    b.slow = 0;
  }
  hit(x, z, D) {
    let h = false;
    this.near(x, z, D, (it2) => {
      const t = TYPES[it2.t];
      if (it2.s > D * 0.4 && hyp(it2.x - x, it2.z - z) < max(it2.hx, it2.hz) + D) h = true;
    });
    return h;
  }
  near(x, z, r, f) {
    const n = ++this.sn, g = this.w.grid, x0 = cl(x - r), x1 = cl(x + r), z0 = cl(z - r), z1 = cl(z + r);
    for (let j = z0; j <= z1; j++) for (let i = x0; i <= x1; i++) {
      const c = g[j * GN + i];
      for (let k = 0; k < c.length; k++) {
        const id = c[k];
        if (this.stamp[id] === n) continue;
        this.stamp[id] = n;
        const it2 = this.items[id];
        if (it2.alive) f(it2);
      }
    }
  }
  eff(b) {
    return b.D * (b.pow === "giant" ? 1.35 : 1);
  }
  ratio(b) {
    return (b.dashT > 0 ? 0.76 : b.pow === "rocket" ? 0.95 : STICK) * (b.pow === "giant" ? 1.35 : 1);
  }
  step(dt) {
    if (this.phase === "over") return;
    for (const b of this.balls) {
      b.X = b.x;
      b.Y = b.y;
      b.Z = b.z;
      b.A = b.qx;
      b.B = b.qy;
      b.C = b.qz;
      b.E = b.qw;
    }
    for (const m of this.w.movers) {
      m.px = m.x;
      m.pz = m.z;
      m.pw = m.yaw;
    }
    this.t += dt;
    if (this.phase === "count") {
      const c = Math.ceil(this.count);
      this.count -= dt;
      if (Math.ceil(this.count) !== c && c <= 4 && c > 1) this.emit("count", { n: c - 1 });
      if (this.count <= 0.2) {
        this.phase = "play";
        this.emit("go");
      }
    }
    if (this.phase === "play") {
      this.time -= dt;
      if (!this.rush && this.time <= 60 && this.total > 90) {
        this.rush = true;
        this.emit("rush");
      }
      if (this.time <= 0) {
        this.time = 0;
        this.phase = "over";
        this.emit("over");
        return;
      }
    }
    const go = this.phase === "play";
    this.move(dt);
    if (go) {
      this.rank();
      for (const b of this.balls) {
        if (!b.alive) {
          b.dead -= dt;
          if (b.dead <= 0 && (b.bot || b.away)) this.respawn(b);
          continue;
        }
        if (b.bot || b.away) this.think(b, dt);
      }
    }
    for (const b of this.balls) if (b.alive) this.roll(b, dt, go);
    if (go) {
      this.meet();
      this.boxes(dt);
      for (const b of this.balls) if (b.alive) this.mega(b, dt);
    }
    this.fly(dt);
    this.regrow();
  }
  rank() {
    const a = this.balls.filter((b) => b.alive).map((b) => b.D).sort((x, y) => y - x);
    this.med = a[a.length >> 1] || START;
    this.top = a[0] || START;
    this.sec = a[1] || START;
    let l = null;
    for (const b of this.balls) {
      if (b.alive && (!l || b.D > l.D)) l = b;
    }
    this.lead = l;
    const p = this.balls.map((b) => b.score).sort((x, y) => y - x);
    this.ref = ((p[1] || 0) + (p[2] || 0) + (p[3] || 0) + (p[4] || 0)) / 4;
  }
  // far ahead in points: each thing is worth less, so the others can still catch up
  fair(b) {
    const m = 1.5 * (this.ref || 0) + 700;
    return b.score > m ? max(0.12, Math.pow(m / b.score, 1.7)) : 1;
  }
  // ---- rolling
  roll(b, dt, go) {
    const D = b.D, f = b.flow, rk = b.pow === "rocket";
    b.dashCd = max(0, b.dashCd - dt);
    b.jumpCd = max(0, b.jumpCd - dt);
    b.prot = max(0, b.prot - dt);
    b.stealCd = max(0, b.stealCd - dt);
    b.slow = max(0, b.slow - dt);
    b.boost = max(0, b.boost - dt);
    b.squash *= Math.exp(-dt * 9);
    b.ghost = max(0, (b.ghost || 0) - dt);
    if (b.rt) b.rt *= Math.exp(-dt);
    if (b.pow && (b.powT -= dt) <= 0) {
      this.emit("powend", { b, p: b.pow });
      b.pow = null;
    }
    if (b.pow === "freeze") {
      for (const o of this.balls) if (o !== b && o.alive && hyp(o.x - b.x, o.z - b.z) < b.D * 4 + 12) o.slow = 0.4;
    }
    b.flowT -= dt;
    if (b.flowT < 0) {
      b.flow = max(0, f - dt * 0.3);
      if (b.flowT < -1.2) b.combo = 0;
    }
    const heavy = 1 - min(0.28, b.lump * 0.5);
    let vm = SPD * Math.pow(D, 0.42) * (0.8 + 0.5 * f) * heavy * (rk ? 1.75 : 1) * (b.slow > 0 ? 0.45 : 1);
    if (b.bot) vm *= 0.9 + 0.1 * b.ai.skill;
    if (b.up) vm *= 1 + 0.01 * (b.up.speed || 0);
    let il = hyp(b.ix, b.iz), ix = b.ix, iz = b.iz;
    if (!go || !il && !rk) {
      ix = iz = 0;
    } else {
      if (il > 1) {
        ix /= il;
        iz /= il;
        il = 1;
      }
      if (rk && il < 0.3) {
        ix = sin(b.face);
        iz = cos(b.face);
      }
    }
    if (b.dashT > 0) {
      b.dashT -= dt;
      const k = vm * 2.2;
      b.vx += (b.dx * k - b.vx) * min(1, dt * 14);
      b.vz += (b.dz * k - b.vz) * min(1, dt * 14);
    } else {
      const ac = vm * (ix || iz ? 3.3 / (1 + 0.07 * D) : 0.85) * (b.ground ? 1 : 0.45) * heavy * dt;
      let ex = ix * vm - b.vx, ez = iz * vm - b.vz;
      const e = hyp(ex, ez);
      if (e > ac) {
        ex *= ac / e;
        ez *= ac / e;
      }
      b.vx += ex;
      b.vz += ez;
    }
    const g = 22 + 1.4 * D;
    if (b.ground) {
      const q = max(0.6, b.R * 0.5), sx = (height(b.x + q, b.z) - height(b.x - q, b.z)) / (2 * q), sz = (height(b.x, b.z + q) - height(b.x, b.z - q)) / (2 * q);
      b.vx -= sx * g * 0.55 * dt;
      b.vz -= sz * g * 0.55 * dt;
      b.vx += b.ox * vm * 0.9 * dt;
      b.vz += b.oz * vm * 0.9 * dt;
    }
    const px = b.x, pz = b.z;
    b.x += b.vx * dt;
    b.z += b.vz * dt;
    const c = coast(b.x, b.z) + b.R * 0.4;
    if (c > -2.5) {
      const e = 0.5, gx = coast(b.x + e, b.z) - coast(b.x - e, b.z), gz = coast(b.x, b.z + e) - coast(b.x, b.z - e), l = hyp(gx, gz) || 1, p = c + 2.5;
      b.x -= gx / l * p;
      b.z -= gz / l * p;
      const vn = (b.vx * gx + b.vz * gz) / l;
      if (vn > 0) {
        b.vx -= gx / l * vn * 1.4;
        b.vz -= gz / l * vn * 1.4;
      }
    }
    b.vy -= g * (b.dashT > 0 && b.vy < 1 ? 0.3 : 1) * dt;
    b.y += b.vy * dt;
    let gr = height(b.x, b.z);
    if (b.R > 2) {
      const q = b.R * 0.5;
      gr = max(gr, (height(b.x + q, b.z) + height(b.x - q, b.z) + height(b.x, b.z + q) + height(b.x, b.z - q)) / 4);
    }
    this.lumps(b, dt);
    const was = b.ground, fl = gr + b.R * 0.985 + b.lift;
    b.ground = false;
    if (b.y < fl) {
      if (b.vy < -4 - 0.5 * D) {
        this.emit("land", { b, v: -b.vy });
        b.squash = min(0.3, -b.vy * 0.014);
        b.vy *= -0.24;
      } else b.vy = max(b.vy, was ? -0.5 : 0);
      b.y = fl;
      b.ground = true;
    } else if (was && b.y - fl < 0.06 * D + 0.05 && b.vy <= 0) {
      b.y = fl;
      b.vy = -0.5;
      b.ground = true;
    }
    b.air = b.ground ? 0 : (b.air || 0) + dt;
    if (b.jb > 0) {
      b.jb -= dt;
      if (this.canJump(b)) this.hop(b);
    }
    if (b.db > 0) {
      b.db -= dt;
      if (b.dashCd <= 0) this.dash(b);
    }
    for (const p of this.w.pads) if (b.ground && hyp(b.x - p.x, b.z - p.z) < 0.9 + b.R && b.D < 9) {
      b.vy = Math.sqrt(2 * g * (2.6 + D * 1.3) * p.p);
      b.ground = false;
      this.emit("pad", { b });
    }
    if (b.out) this.glide(b, dt, gr);
    else if (go) this.touch(b, dt);
    if (go && !b.out) {
      const il_ = ix || iz, slow = hyp(b.x - px, b.z - pz) < vm * dt * 0.2;
      if (b.deep > 0.05 * b.R || b.hits > 0 && il_ && slow) b.jam = (b.jam || 0) + dt * (b.deep > 0.05 * b.R ? 2 : 1);
      else b.jam = max(0, (b.jam || 0) - dt * 3);
      if (b.jam > 0.4) {
        b.jam = 0;
        this.wayOut(b, ix, iz, vm);
      }
    }
    const dx = b.x - px, dz = b.z - pz, d = hyp(dx, dz);
    if (d > 1e-5) {
      spin(b, dz / d, 0, -dx / d, d / b.R);
      const a = Math.atan2(b.vx, b.vz);
      let t = a - b.face;
      t = ((t + PI) % (2 * PI) + 2 * PI) % (2 * PI) - PI;
      b.face += t * min(1, dt * 8);
    }
    b.spd = d / dt;
  }
  // things that stick out make the ball hop and wobble
  lumps(b, dt) {
    const s = b.stuck, n = s.length;
    let m = 0, wx = 0, wz = 0, tot = 0;
    if (b.bot && b.R < 1) return void (b.lift *= 0.9);
    rot(b, 0, -1, 0, V, true);
    const dx = V[0], dy = V[1], dz = V[2];
    for (let i = 0; i < n; i++) {
      const k = s[i], dt_ = k.dx * dx + k.dy * dy + k.dz * dz;
      if (dt_ > 0.25) {
        const e = dt_ * k.r + k.er * 0.8 * dt_ * dt_ - b.R;
        if (e > m) m = e;
      }
      const w = k.s * k.s;
      tot += w;
      if (!b.bot) {
        rot(b, k.dx * w, k.dy * w, k.dz * w, U);
        wx += U[0];
        wz += U[2];
      }
    }
    m = min(m, b.R * 0.42) * 0.62;
    b.lift += (m - b.lift) * min(1, dt * (m > b.lift ? 17 : 9));
    let l = 0;
    for (let i = 0; i < n; i++) l = max(l, s[i].out);
    b.lump += (clamp(l / b.R, 0, 1) - b.lump) * min(1, dt * 3);
    const q = b.R * b.R * 9 + tot;
    b.ox = wx / q * 0.55;
    b.oz = wz / q * 0.55;
  }
  // push a ball out of a box (o has x,y,z centre or floor, half sizes, yaw and maybe pitch). It slides along, it does not bounce about
  box(b, o, ramp, hx = o.hx, hy = o.hy, hz = o.hz, cy = o.y) {
    const cw = cos(o.yaw), sw = sin(o.yaw);
    let x = b.x - o.x, y = b.y - cy, z = b.z - o.z, lx = x * cw - z * sw, lz = x * sw + z * cw, ly = y;
    if (ramp) {
      const cp = cos(o.pitch), sp = sin(o.pitch), a = ly * cp + lz * sp, c = -ly * sp + lz * cp;
      ly = a;
      lz = c;
    }
    const qx = clamp(lx, -hx, hx), qy = clamp(ly, -hy, hy), qz = clamp(lz, -hz, hz);
    let nx = lx - qx, ny = ly - qy, nz = lz - qz, d = hyp(nx, ny, nz);
    if (d >= b.R) return 0;
    if (d < 1e-5) {
      nx = lx / hx;
      nz = lz / hz;
      ny = 0;
      if (Math.abs(nx) > Math.abs(nz)) {
        nz = 0;
        nx = Math.sign(nx) || 1;
        d = -(hx - Math.abs(lx));
      } else {
        nx = 0;
        nz = Math.sign(nz) || 1;
        d = -(hz - Math.abs(lz));
      }
    } else {
      nx /= d;
      ny /= d;
      nz /= d;
    }
    const pen = b.R - d;
    if (ramp) {
      const cp = cos(o.pitch), sp = sin(o.pitch), a = ny * cp - nz * sp, c = ny * sp + nz * cp;
      ny = a;
      nz = c;
    }
    const wx = nx * cw + nz * sw, wz = -nx * sw + nz * cw, vn = b.vx * wx + b.vy * ny + b.vz * wz;
    b.x += wx * pen;
    b.y += ny * pen;
    b.z += wz * pen;
    this.pen = pen;
    this.nx = wx;
    this.nz = wz;
    if (vn < 0) {
      b.vx -= wx * vn;
      b.vy -= ny * vn;
      b.vz -= wz * vn;
    }
    if (ny > 0.45) b.ground = true;
    else if (ny > 0.1 && !ramp && b.ix * wx + b.iz * wz < -0.25) b.vy = max(b.vy, (1 + 2.2 * Math.sqrt(b.D)) * min(1, ny * 3));
    return ny > 0.45 ? 1e-3 : max(1e-3, -vn);
  }
  // how far a point is from the solid part of a thing
  gap(it2, x, y, z) {
    const t = TYPES[it2.t], c = cos(it2.yaw), s = sin(it2.yaw), a = x - it2.x, b = z - it2.z, lx = a * c - b * s, lz = a * s + b * c, k = t.col === "t", hx = k ? t.tr : it2.hx, hz = k ? t.tr : it2.hz, y0 = t.col === "u" ? it2.hy * 1.4 : 0;
    return hyp(lx - clamp(lx, -hx, hx), y - it2.y - clamp(y - it2.y, y0, it2.hy * 2), lz - clamp(lz, -hz, hz));
  }
  free(b, x, z, R = b.R * 0.94) {
    if (coast(x, z) + b.R * 0.4 > -2.5) return false;
    const y = height(x, z) + b.R, E = b.D * 0.98;
    let ok = true;
    this.near(x, z, b.R, (it2) => {
      if (!ok || it2.s <= E && it2.s < 7.2) return;
      const t = TYPES[it2.t];
      if (t.col !== "n" && t.col !== "r" && this.gap(it2, x, y, z) < R) ok = false;
    });
    return ok;
  }
  wayOut(b, ix, iz, vm) {
    const q = b.D * 0.42;
    for (let k = 0; k < 8; k++) {
      const a = k * PI / 4;
      if (this.free(b, b.x + cos(a) * q, b.z + sin(a) * q, b.R * 0.9)) return;
    }
    const a0 = ix || iz ? Math.atan2(iz, ix) : 0;
    let best = null, bc = 1e9;
    for (const f of [0.8, 1.2, 1.7, 2.4, 3.2]) for (let k = 0; k < 12; k++) {
      const a = a0 + k * PI / 6, x = b.x + cos(a) * f * b.D, z = b.z + sin(a) * f * b.D, c = f - (ix || iz ? 0.35 * cos(k * PI / 6) : 0);
      if (c < bc && this.free(b, x, z)) {
        bc = c;
        best = [x, z];
      }
    }
    if (!best) return;
    const d = hyp(best[0] - b.x, best[1] - b.z);
    b.out = { x0: b.x, z0: b.z, x1: best[0], z1: best[1], y0: b.y, t: 0, T: 0.28 + 0.16 * Math.sqrt(d / b.D) + 0.02 * b.D };
    this.emit("pop", { b });
  }
  glide(b, dt, gr) {
    const o = b.out;
    o.t += dt;
    const u = min(1, o.t / o.T), e = u * u * (3 - 2 * u), y1 = height(o.x1, o.z1) + b.R;
    b.x = o.x0 + (o.x1 - o.x0) * e;
    b.z = o.z0 + (o.z1 - o.z0) * e;
    b.y = max(gr + b.R, o.y0 + (y1 - o.y0) * e + sin(u * PI) * b.D * 0.75);
    b.vx = (o.x1 - o.x0) / o.T;
    b.vz = (o.z1 - o.z0) / o.T;
    b.vy = 0;
    b.ground = false;
    if (u >= 1) b.out = null;
  }
  // ---- sticking
  touch(b, dt) {
    const E = b.D * this.ratio(b), R = b.R;
    const mag = b.pow === "magnet" ? b.D * 1.6 + 2.2 : 0;
    const go = (it2) => {
      const t = TYPES[it2.t];
      if (t.col === "n") return;
      const c = cos(it2.yaw), s = sin(it2.yaw), x = b.x - it2.x, y = b.y - it2.y, z = b.z - it2.z, lx = x * c - z * s, lz = x * s + z * c;
      const d = hyp(lx - clamp(lx, -it2.hx, it2.hx), y - clamp(y, 0, it2.hy * 2), lz - clamp(lz, -it2.hz, it2.hz));
      if (it2.s <= E) {
        if (d < R * 1.04 + (b.bot ? 0 : min(0.2, 0.1 + 0.05 * b.D))) return this.stick(b, it2);
        if (d < mag) return this.pull(b, it2);
        return;
      }
      if (d >= R) return;
      if (this.topples(b, it2)) {
        this.knock(b, it2);
        return;
      }
      blk.push(it2);
    };
    const blk = this.blk || (this.blk = []);
    blk.length = 0;
    b.deep = 0;
    b.hits = 0;
    this.near(b.x, b.z, R + 0.3 + mag, go);
    for (const m of this.w.movers) if (m.alive && Math.abs(m.x - b.x) < R + mag + 6 && Math.abs(m.z - b.z) < R + mag + 6) go(m);
    if (!blk.length) return;
    let hit = 0, hi = null, nx = 0, nz = 0;
    for (let r = 0; r < 5; r++) {
      let any = 0;
      for (const it2 of blk) {
        if (!it2.alive) continue;
        this.pen = 0;
        const v = this.solid1(b, it2);
        if (v < 0) continue;
        if (this.pen > 2e-3 * R) any = max(any, this.pen);
        if (v > 5e-4 && r === 0) b.hits++;
        if (v > hit) {
          hit = v;
          hi = it2;
          nx = this.nx;
          nz = this.nz;
        }
      }
      b.deep = any;
      if (!any) break;
    }
    if (hi && hit > 1.2 + b.D * 0.5) {
      if (b.hits < 2) {
        b.vx += nx * hit * 0.3;
        b.vz += nz * hit * 0.3;
      }
      if (!(hi.wob > 0.35)) hi.wob = 1;
      b.flow *= 0.6;
      this.emit("bump", { b, it: hi, v: min(1, hit / 8) });
    }
  }
  solid1(b, it2) {
    const t = TYPES[it2.t];
    if (t.col === "r") {
      const c = cos(it2.yaw), s = sin(it2.yaw), L = it2.hz, h = it2.hy * 2, a = Math.atan2(h, L), W2 = { yaw: it2.yaw, pitch: -a }, q = 0.4, cx = L / 2 - sin(a) * q, cyy = h / 2 - cos(a) * q;
      W2.x = it2.x + cx * s;
      W2.z = it2.z + cx * c;
      W2.y = it2.y + cyy;
      const v1 = this.box(b, W2, true, it2.hx, q, hyp(L, h) / 2);
      W2.x = it2.x - L / 2 * s;
      W2.z = it2.z - L / 2 * c;
      W2.pitch = 0;
      W2.y = it2.y + h / 2;
      const v = max(v1, this.box(b, W2, false, it2.hx, h / 2, L / 2));
      return v === v1 ? -1 : v;
    }
    if (t.col === "t") return this.box(b, it2, false, t.tr, it2.hy, t.tr, it2.y + it2.hy);
    if (t.col === "u") return this.box(b, it2, false, it2.hx, it2.hy * 0.3, it2.hz, it2.y + it2.hy * 1.7);
    return this.box(b, it2, false, it2.hx, it2.hy, it2.hz, it2.y + it2.hy);
  }
  // things a little too big to stick, but smaller than the ball, go flying instead of stopping you. Houses stand
  topples(b, it2) {
    if (it2.s > b.D * 0.98 || it2.s > 7.2 || TYPES[it2.t].col === "r") return false;
    return hyp(b.ix, b.iz) > 0.25 || (b.spd || 0) > 1 + b.D * 0.5;
  }
  knock(b, it2) {
    const k = it2.s / b.D, dx = it2.x - b.x, dz = it2.z - b.z, l = hyp(dx, dz) || 1, x = it2.x, y = it2.y, z = it2.z, w = it2.yaw;
    this.take(it2);
    const o = this.drop(it2.t, x, y + 0.05, z, b.vx * 1.1 + dx / l * (1.5 + b.D * 0.3), 2.6 + 1.5 * Math.sqrt(b.D), b.vz * 1.1 + dz / l * (1.5 + b.D * 0.3), null, it2.i);
    o.yaw = w;
    o.sp *= 0.5;
    o.life = 14;
    b.vx *= 1 - 0.18 * k;
    b.vz *= 1 - 0.18 * k;
    this.emit("knock", { b, t: it2.t, s: it2.s, x, y: y + it2.hy, z });
    return o;
  }
  take(it2) {
    it2.alive = false;
    this.net && this.net.push([1, it2.i]);
    it2.back = this.t + 26 + min(50, it2.s * 7) + this.R() * 14;
    if (it2.kids) for (const k of it2.kids) {
      const q = this.items[k];
      if (q.alive && q.par === it2.i) {
        q.alive = false;
        q.back = it2.back + 0.5;
        this.drop(q.t, q.x, q.y + 0.1, q.z, (this.R() - 0.5) * 3, 3, (this.R() - 0.5) * 3);
      }
    }
  }
  pull(b, it2) {
    this.take(it2);
    this.drop(it2.t, it2.x, it2.y + it2.hy, it2.z, 0, 2, 0, b);
  }
  drop(t, x, y, z, vx, vy, vz, to, src = -1) {
    if (this.loose.length > 150) {
      const o2 = this.loose.shift();
      this.net && this.net.push([4, o2.id]);
    }
    const o = { id: this.lid = this.lid + 1 & 65535, t, s: TYPES[t].s, x, y, z, vx, vy, vz, yaw: this.R() * 6.28, sp: (this.R() - 0.5) * 9, a: 0, to: to || null, src };
    this.loose.push(o);
    this.net && this.net.push([3, o]);
    return o;
  }
  stick(b, it2) {
    this.take(it2);
    this.src = it2.i;
    const c = cos(it2.yaw / 2), s = sin(it2.yaw / 2);
    this.glue(b, it2.t, it2.x - b.x, it2.y + it2.hy - b.y, it2.z - b.z, { qx: 0, qy: s, qz: 0, qw: c });
    this.src = -1;
    this.gain(b, it2.s, it2.t);
  }
  glue(b, t, x, y, z, q) {
    const T = TYPES[t], l = hyp(x, y, z) || 1;
    x /= l;
    y /= l;
    z /= l;
    rot(b, x, y, z, V, true);
    const a = -b.qx, d = -b.qy, e = -b.qz, w = b.qw, k = {
      t,
      s: T.s,
      dx: V[0],
      dy: V[1],
      dz: V[2],
      age: 0,
      die: 0,
      qx: w * q.qx + a * q.qw + d * q.qz - e * q.qy,
      qy: w * q.qy - a * q.qz + d * q.qw + e * q.qx,
      qz: w * q.qz + a * q.qy - d * q.qx + e * q.qw,
      qw: w * q.qw - a * q.qx - d * q.qy - e * q.qz
    };
    rot(k, 1, 0, 0, U);
    let er = Math.abs(U[0] * V[0] + U[1] * V[1] + U[2] * V[2]) * T.d[0] / 2;
    rot(k, 0, 1, 0, U);
    er += Math.abs(U[0] * V[0] + U[1] * V[1] + U[2] * V[2]) * T.d[1] / 2;
    rot(k, 0, 0, 1, U);
    er += Math.abs(U[0] * V[0] + U[1] * V[1] + U[2] * V[2]) * T.d[2] / 2;
    k.er = er;
    let up = 0;
    const R = b.R;
    for (const o of b.stuck) {
      const c = o.dx * k.dx + o.dy * k.dy + o.dz * k.dz;
      if (c < 0.5) continue;
      const reach = (o.s + k.s) * 0.34 / (o.r || R), an = Math.acos(min(1, c));
      if (an < reach) up = max(up, (o.up || 0) + o.er * 1.05 * (1 - an / reach));
    }
    k.up = min(up, 0.42 * R);
    b.stuck.push(k);
    this.seat(b, k);
    k.id = b.kid = (b.kid || 0) + 1 & 65535;
    this.net && this.net.push([2, b.i, k, this.src]);
    const mx = b.bot ? 26 : 110;
    if (b.stuck.length > mx) {
      let w2 = 1e9, wi = 0;
      for (let i = 0; i < b.stuck.length - 8; i++) {
        const o2 = b.stuck[i], v = o2.s * (o2.die ? 0 : 1);
        if (v < w2) {
          w2 = v;
          wi = i;
        }
      }
      const o = b.stuck.splice(wi, 1)[0];
      this.net && this.net.push([5, b.i, o.id]);
    }
    return k;
  }
  seat(b, k) {
    const u = min(k.up || 0, 0.3 * b.R), e = k.er * 0.8;
    k.r = b.R + e * 0.3 + u - b.R * 0.02;
    k.out = e * 1.3 + u;
  }
  // things sit pressed into the shell and a bit smaller, so the ball always looks like the big one
  gain(b, s, t, mul = 1) {
    const pr = b.D;
    let g = 0.25 * s * s * this.growK * mul;
    if (b.bot) g *= 0.5 + 0.42 * b.ai.skill;
    g *= 1 + 1.7 * max(0, 1 - b.D / 3);
    if (b.boost > 0) g *= 2.4;
    if (b.pow === "double") g *= 2;
    g /= 1 + Math.pow(b.D / 7, 1.4);
    if (this.lead === b && b.D > 1.3 * this.sec && b.D > 1.5) g *= max(0.28, Math.pow(1.3 * this.sec / b.D, 1.3));
    this.setD(b, Math.sqrt(b.D * b.D + g));
    for (const k of b.stuck) this.seat(b, k);
    b.combo++;
    b.flow = min(1, b.flow + 0.035 + 0.3 * s / b.D);
    b.flowT = 1.25;
    b.picked++;
    b.rt = (b.rt || 0) + 1;
    const p = max(1, Math.round(points(s) * clamp(s / b.D / 0.3, 0.05, 1) * (1 + b.flow) * (this.rush ? 2 : 1) * this.fair(b) / (1 + 0.3 * b.rt)));
    b.score += p;
    b.best = max(b.best, b.score);
    if (!b.bot || b.D > 1) this.emit("stick", { b, t, s, p, x: b.x, y: b.y, z: b.z });
    if (!b.bot && t === TI.coin) this.emit("coin", { b });
    if (b.boost > 0 && b.D >= b.lostD * 0.85) {
      b.boost = 0;
      if (!b.bot) this.emit("caught", { b });
    }
  }
  shed(b, n, loss) {
    for (let i = 0; i < n && b.stuck.length; i++) {
      const k = b.stuck.splice(max(0, b.stuck.length - 1 - (this.R() * 12 | 0)), 1)[0];
      if (!k) break;
      this.net && this.net.push([5, b.i, k.id]);
      rot(b, k.dx, k.dy, k.dz, V);
      const sp = 3 + b.D * 0.8;
      this.drop(k.t, b.x + V[0] * k.r, b.y + V[1] * k.r, b.z + V[2] * k.r, V[0] * sp + b.vx * 0.3, 4 + b.D * 0.5, V[2] * sp + b.vz * 0.3);
    }
    if (loss) this.setD(b, b.D * (1 - loss));
  }
  // loose pieces fly, bounce, and can be picked up by anyone
  fly(dt) {
    const L = this.loose;
    for (let i = L.length - 1; i >= 0; i--) {
      const o = L[i], T = TYPES[o.t];
      o.a += dt;
      let got = false;
      if (o.to) {
        const b = o.to;
        if (!b.alive) {
          o.to = null;
          continue;
        }
        const dx = b.x - o.x, dy = b.y - o.y, dz = b.z - o.z, d = hyp(dx, dy, dz) || 1, v = (9 + b.D * 4) * min(1.6, 0.5 + o.a * 2.5);
        o.vx = dx / d * v + b.vx;
        o.vy = dy / d * v;
        o.vz = dz / d * v + b.vz;
        if (d < b.R + T.d[1] * 0.5 + v * dt) {
          got = b;
        }
      } else {
        if (o.a > 0.45) {
          for (const b of this.balls) if (b.alive && o.s <= b.D * this.ratio(b) && hyp(b.x - o.x, b.y - o.y - T.d[1] / 2, b.z - o.z) < b.R + max(T.d[0], T.d[1]) * 0.45 + (b.bot ? 0 : 0.15)) {
            got = b;
            break;
          }
        }
      }
      this.fall(o, T, dt);
      if (got) {
        L.splice(i, 1);
        this.net && this.net.push([4, o.id]);
        this.glue(got, o.t, o.x - got.x, o.y + T.d[1] / 2 - got.y, o.z - got.z, { qx: 0, qy: sin(o.yaw / 2), qz: 0, qw: cos(o.yaw / 2) });
        this.gain(got, o.s, o.t, o.to ? 1 : 0.8);
      } else if (o.a > (o.life || 16)) L.splice(i, 1);
    }
  }
  fall(o, T, dt) {
    if (!o.to) o.vy -= 24 * dt;
    o.x += o.vx * dt;
    o.y += o.vy * dt;
    o.z += o.vz * dt;
    o.yaw += o.sp * dt;
    if (o.to) return;
    const g = height(o.x, o.z);
    o.rest = false;
    if (o.y <= g && o.vy <= 0) {
      const v = -o.vy;
      o.y = g;
      if (v > 2.2) {
        o.vy = v * 0.34;
        o.vx *= 0.7;
        o.vz *= 0.7;
        o.sp *= 0.5;
      } else {
        o.vy = 0;
        o.rest = true;
        const k = Math.exp(-dt * 9);
        o.vx *= k;
        o.vz *= k;
        o.sp *= k;
      }
    }
    if (o.s > 0.7 && o.y - g < 2) this.near(o.x, o.z, o.s * 0.5, (it2) => {
      const t = TYPES[it2.t];
      if (it2.s < 0.9 || it2.hy < 0.35 || t.col === "n" || t.col === "r" || o.y > it2.y + it2.hy * 1.6) return;
      const c = cos(it2.yaw), s = sin(it2.yaw), x = o.x - it2.x, z = o.z - it2.z, k = t.col === "t", hx = k ? t.tr : it2.hx, hz = k ? t.tr : it2.hz, m = min(T.d[0], T.d[2]) * 0.5, lx = x * c - z * s, lz = x * s + z * c, px = hx + m - Math.abs(lx), pz = hz + m - Math.abs(lz);
      if (px <= 0 || pz <= 0) return;
      let ax = 0, az = 0;
      if (px < pz) ax = (lx < 0 ? -1 : 1) * min(px, dt * 5);
      else az = (lz < 0 ? -1 : 1) * min(pz, dt * 5);
      o.x += ax * c + az * s;
      o.z += -ax * s + az * c;
    });
  }
  regrow() {
    if ((this._rg = (this._rg || 0) + 1) % 20) return;
    for (const it2 of this.items) if (!it2.alive && it2.back < this.t) {
      if (it2.par != null && !this.items[it2.par].alive) {
        it2.back = this.t + 2;
        continue;
      }
      let ok = true;
      for (const b of this.balls) if (b.alive && hyp(b.x - it2.x, b.z - it2.z) < b.D * (b.bot ? 1.2 : 3.2) + max(it2.hx, it2.hz) + (b.bot ? 3 : 9)) {
        ok = false;
        break;
      }
      if (ok) {
        it2.alive = true;
        it2.born = this.t;
        if (it2.mv && it2.mv.kind !== "car") {
          it2.x = it2.mv.hx;
          it2.z = it2.mv.hz;
          it2.y = height(it2.x, it2.z);
        }
        this.net && this.net.push([7, it2.i]);
      } else it2.back = this.t + 2;
    }
  }
  // ---- rivals
  // who can eat whom: people only need to be a little bigger, bots clearly bigger, and bots leave crumbs alone
  canEat(a, b) {
    const q = this.eff(a) / this.eff(b), h = !a.bot || a.person;
    return q >= (h ? EAT : BEAT) && (h || q < 1 / TINY);
  }
  safe(b) {
    return b.prot > 0 || b.pow === "shield";
  }
  meet() {
    const B = this.balls;
    for (let i = 0; i < B.length; i++) {
      const a = B[i];
      if (!a.alive) continue;
      for (let j = i + 1; j < B.length; j++) {
        const b = B[j];
        if (!b.alive || !a.alive) continue;
        const d = hyp(b.x - a.x, b.y - a.y, b.z - a.z);
        if (d <= a.R + b.R) this.contact(a, b);
      }
    }
  }
  mugs(s, b) {
    if (!(s.dashT > 0 && b.dashT <= 0 && s.stealCd <= 0) || this.eff(b) > 4 * this.eff(s)) return false;
    const x = b.x - s.x, z = b.z - s.z;
    return s.vx * x + s.vz * z > -(b.vx * x + b.vz * z);
  }
  // the smaller one dashed into the bigger one, and not the other way round
  contact(a, b) {
    const big = this.eff(a) > this.eff(b) ? a : b, sml = big === a ? b : a, can = this.canEat(big, sml);
    if (this.mugs(sml, big) && this.eff(big) > this.eff(sml) * 1.02) {
      sml.stealCd = 1.6;
      if (!sml.bot) sml.prot = max(sml.prot, 0.9);
      const n = min(7, big.stuck.length);
      this.shed(big, n, 0.045);
      this.setD(sml, Math.sqrt(sml.D * sml.D + min(0.03 * big.D * big.D, 0.12 * sml.D * sml.D)));
      const p = Math.round(big.score * 0.03) + 10;
      big.score = max(0, big.score - p);
      sml.score += p;
      this.emit("steal", { b: sml, o: big, p });
      this.part(sml, big, 1.5);
      return;
    }
    if (can && !this.safe(sml)) {
      this.eat(big, sml);
      return;
    }
    if (!can && this.eff(big) * TINY >= this.eff(sml)) return;
    const v = hyp(a.vx - b.vx, a.vz - b.vz), g = can && this.safe(sml);
    this.part(a, b, 1);
    if (g) {
      if (!(big.gT > this.t)) {
        big.gT = this.t + 0.4;
        this.emit("guard", { b: big, o: sml });
      }
    } else if (v > 3) {
      this.emit("clash", { b: a, o: b, v });
      if (!this.safe(sml)) {
        const l = hyp(a.vx, a.vz) < hyp(b.vx, b.vz) ? a : b;
        this.shed(l, 2, 0.01);
      }
    }
  }
  part(a, b, k) {
    let dx = a.x - b.x, dz = a.z - b.z;
    const d = hyp(dx, dz) || 1;
    dx /= d;
    dz /= d;
    const ma = a.D * a.D, mb = b.D * b.D, o = max(0, a.R + b.R - d) + 0.02, v = (4 + 0.5 * min(a.D, b.D) * 2) * k, wa = mb / (ma + mb), wb = ma / (ma + mb);
    a.x += dx * o * wa;
    a.z += dz * o * wa;
    b.x -= dx * o * wb;
    b.z -= dz * o * wb;
    a.vx += dx * v * wa * 2;
    a.vz += dz * v * wa * 2;
    b.vx -= dx * v * wb * 2;
    b.vz -= dz * v * wb * 2;
    a.dashT = min(a.dashT, 0.02);
  }
  eat(a, b) {
    const king = this.lead === b && b.D > 1.5, p = Math.round((b.score * 0.15 + 20 * b.D) * (king ? 2 : 1) * this.fair(a)), n = min(9, b.stuck.length);
    for (let i = 0; i < n; i++) {
      const k = b.stuck[b.stuck.length - 1 - i];
      rot(b, k.dx, k.dy, k.dz, V);
      const q = {};
      if (k.s < a.D * 0.8 && i % 2) this.glue(a, k.t, b.x - a.x + V[0] * b.R, b.y - a.y + V[1] * b.R, b.z - a.z + V[2] * b.R, { qx: 0, qy: 0, qz: 0, qw: 1 });
      else this.drop(k.t, b.x + V[0] * b.R, b.y + V[1] * b.R, b.z + V[2] * b.R, V[0] * 6, 6 + b.D * 0.4, V[2] * 6);
    }
    const d0 = a.D;
    let g = max(0.05 * a.D * a.D * min(1, 3 * b.D / a.D), min(0.6 * b.D * b.D, 0.5 * a.D * a.D)) * (a.boost > 0 ? 1.4 : 1);
    if (this.lead === a && a.D > 1.3 * this.sec) g *= max(0.15, Math.pow(1.3 * this.sec / a.D, 1.6));
    this.setD(a, Math.sqrt(a.D * a.D + g));
    for (const k of a.stuck) this.seat(a, k);
    a.score += p;
    a.best = max(a.best, a.score);
    a.eats++;
    a.flow = 1;
    a.flowT = 2;
    a.squash = 0.25;
    if (a.pow !== "shield") a.prot = 0;
    b.alive = false;
    b.mega = 0;
    b.deaths++;
    b.lostD = b.D;
    b.by = a;
    b.dead = b.bot ? 3 + this.R() * 3 : 0;
    const keep = Math.round(b.score * 0.4);
    b.lostS = b.score - keep;
    b.score = keep;
    this.emit("eat", { b: a, o: b, p, king, g: a.D / d0 - 1 });
  }
  // comeback: keep 40% of the score, start with a bit of your old size and grow twice as fast until you catch up
  respawn(b) {
    const D = clamp(max(this.floor(), b.lostD * 0.35), START, max(START, this.top * 0.45));
    this.spawn(b, D);
    b.boost = 75;
    b.lostD = max(b.lostD, D * 1.8);
    this.emit("spawn", { b });
  }
  floor() {
    const u = 1 - this.time / this.total;
    return START + 3.2 * Math.pow(u, 1.4);
  }
  // later in the round you come back bigger
  // reaching the biggest size: a bonus once a round and a golden glow for a while. You keep everything
  mega(b, dt) {
    if (b.mega > 0) b.mega = max(0, b.mega - dt);
    if (!b.full && b.D >= MAXD - 0.01) {
      b.full = true;
      b.mega = 12;
      const p = Math.round(1500 * (this.rush ? 2 : 1) * this.fair(b));
      b.score += p;
      this.emit("mega", { b, p });
    }
  }
  // ---- abilities
  // both remember a press that came a moment too early, and they work together: dash in the air, or jump out of a dash for a long leap
  dash(b) {
    if (!b.alive || this.phase !== "play") return false;
    if (b.dashCd > 0) {
      if (b.dashCd < 0.18) b.db = 0.2;
      return b.db > 0;
    }
    b.db = 0;
    let x = b.ix, z = b.iz, l = hyp(x, z);
    if (l < 0.2) {
      x = sin(b.face);
      z = cos(b.face);
      l = 1;
    }
    b.dx = x / l;
    b.dz = z / l;
    b.dashT = 0.42 + 0.014 * b.D;
    b.dashCd = 3.2 * (1 - 0.03 * (b.up ? b.up.dash || 0 : 0));
    if (!b.ground) b.vy = max(b.vy * 0.5, 1.2 + 0.5 * b.D);
    this.emit("dash", { b, air: !b.ground });
    return true;
  }
  canJump(b) {
    return b.jumpCd <= 0 && (b.ground || (b.air || 0) < 0.13 && b.vy < 2);
  }
  jump(b) {
    if (!b.alive || this.phase !== "play") return false;
    if (!this.canJump(b)) {
      b.jb = 0.17;
      return true;
    }
    this.hop(b);
    return true;
  }
  hop(b) {
    const g = 22 + 1.4 * b.D, leap = b.dashT > 0;
    b.jb = 0;
    b.vy = Math.sqrt(2 * g * (0.95 * b.D + 0.55) * (leap ? 1.2 : 1));
    if (leap) b.dashT += 0.12;
    b.ground = false;
    b.air = 1;
    b.jumpCd = 0.75;
    this.emit("jump", { b, leap });
  }
  use(b) {
    if (!b.slot || !b.alive || this.phase !== "play") return false;
    const p = b.slot;
    b.slot = null;
    b.pow = p;
    b.powT = POW[p].t[(b.lvl[p] || 1) - 1];
    if (p === "rocket") b.prot = max(b.prot, 0.3);
    this.emit("power", { b, p });
    return true;
  }
  boxes(dt) {
    for (const q of this.w.boxes) {
      if (!q.on) {
        if (q.back < this.t) {
          q.on = true;
          this.net && this.net.push([9, this.w.boxes.indexOf(q)]);
        }
        continue;
      }
      for (const b of this.balls) if (b.alive && !b.slot && hyp(b.x - q.x, b.z - q.z) < b.R + 0.7 && b.y - b.R < q.y + 1.9) {
        q.on = false;
        this.net && this.net.push([8, this.w.boxes.indexOf(q)]);
        q.back = this.t + 18;
        b.slot = b.own[this.R() * b.own.length | 0];
        this.emit("box", { b, q, p: b.slot });
        break;
      }
    }
    for (const l of this.balls) {
      if (!l.alive || l.D < 3.5) continue;
      const q = max(l.D / (2.3 * this.med), l === this.lead ? l.D / (1.45 * this.sec) : 0);
      if (q > 1) {
        this.setD(l, l.D * (1 - (l.flow < 0.3 ? 2 : 1) * min(0.011, 4e-3 + 0.012 * (q - 1)) * dt));
        if (this.R() < dt * 0.5) this.shed(l, 1, 0);
      }
    }
  }
  // ---- bots
  think(b, dt) {
    const a = b.ai;
    a.t -= dt;
    a.hunt = (a.hunt || 0) - dt;
    a.mug = (a.mug || 0) - dt;
    a.rest = (a.rest || 0) - dt;
    if (a.t <= 0) {
      a.t = 0.18 + 0.3 * (1 - a.skill) + this.R() * 0.12;
      let fx = 0, fz = 0, fl = 0, prey = null, pv = 0;
      for (const o of this.balls) {
        if (o === b || !o.alive) continue;
        const dx2 = o.x - b.x, dz2 = o.z - b.z, d = hyp(dx2, dz2) - o.R - b.R;
        if (this.canEat(o, b) && b.pow !== "shield") {
          const s = 3 + o.D * 1.5 + 4 * a.skill;
          if (d < 2.5 + b.D * 1.5 && b.dashCd <= 0 && o.D < b.D * 3 && o.dashT <= 0 && a.nerve > 0.45 && b.stealCd <= 0 && this.R() < (o.bot ? 0.5 : 0.16) * a.skill) {
            b.ix = dx2 / (d + o.R + b.R);
            b.iz = dz2 / (d + o.R + b.R);
            if (d < 1.2 + b.D * 0.9) this.dash(b);
            a.mug = 0.7;
          }
          if (d < s && !(a.mug > 0)) {
            const w = 1 - d / s;
            fx -= dx2 / (d + o.R + b.R) * w;
            fz -= dz2 / (d + o.R + b.R) * w;
            fl = max(fl, w);
          }
        } else if (this.eff(b) > this.eff(o) * BEAT * 1.03 && o.D > b.D * TINY && !this.safe(o)) {
          const s = (3 + b.D * 2.3) * (0.3 + 0.8 * a.nerve);
          if (d < s && a.rest <= 0) {
            const v = o.D / b.D * (1 - d / s) * (this.lead === o ? 1.5 : 1) * (o.bot ? 1 : 0.6);
            if (v > pv) {
              pv = v;
              prey = o;
            }
          }
        }
      }
      if (fl > 0.12) {
        a.mode = "flee";
        const l2 = hyp(fx, fz) || 1;
        a.tx = b.x + fx / l2 * 14;
        a.tz = b.z + fz / l2 * 14;
        const c = coast(a.tx, a.tz);
        if (c > -6) {
          a.tx *= 0.5;
          a.tz *= 0.5;
        }
        if (fl > 0.55 && this.R() < 0.5 * a.skill) this.dash(b);
      } else if (prey && (a.hunt > 0 || this.R() < 0.1 + 0.5 * a.nerve)) {
        if (!(a.hunt > 0)) {
          a.hunt = 1.6 + 2 * a.nerve;
          a.chase = 0;
        }
        if (++a.chase > 9 + 10 * a.nerve) {
          a.rest = 5 + this.R() * 6;
          a.hunt = 0;
        }
        a.mode = "hunt";
        const k2 = 0.35;
        a.tx = prey.x + prey.vx * k2;
        a.tz = prey.z + prey.vz * k2;
        if (hyp(prey.x - b.x, prey.z - b.z) < b.D * 2 + 2 && this.R() < 0.25 * a.skill) this.dash(b);
      } else {
        a.mode = "loot";
        if (!a.tar || !a.tar.alive || this.R() < 0.12) a.tar = this.seek(b);
        if (a.tar) {
          a.tx = a.tar.x;
          a.tz = a.tar.z;
        } else if (hyp(a.tx - b.x, a.tz - b.z) < 3 + b.D || this.R() < 0.04) {
          const s = [[0, 0], [0, -62], [0, 62], [-62, 0], [62, 0], [-60, -60], [60, -60], [-62, 62], [62, 62]][this.R() * 9 | 0];
          a.tx = s[0] + (this.R() - 0.5) * 30;
          a.tz = s[1] + (this.R() - 0.5) * 30;
        }
      }
      if (b.slot && (this.R() < 0.1 || a.mode === "flee" && (b.slot === "shield" || b.slot === "rocket") || a.mode === "hunt")) this.use(b);
      if (a.mode === "loot" && b.dashCd <= 0 && this.R() < 0.03) this.dash(b);
    }
    const dx = a.tx - b.x, dz = a.tz - b.z, l = hyp(dx, dz) || 1;
    let x = dx / l, z = dz / l;
    if ((b.spd || 0) < 0.9 * Math.pow(b.D, 0.4) && l > 1) a.stuck += dt;
    else a.stuck = max(0, a.stuck - dt * 2);
    if (a.stuck > 0.6) {
      (a.bad ||= []).push(a.tar);
      if (a.bad.length > 6) a.bad.shift();
      a.av = 0.8 + this.R() * 1.1;
      a.turn = (this.R() < 0.5 ? 1 : -1) * (1.3 + this.R());
      a.stuck = 0;
      a.tar = null;
      if (this.R() < 0.5) this.jump(b);
    }
    if (a.av > 0) {
      a.av -= dt;
      const c = cos(a.turn), s = sin(a.turn), t = x * c - z * s;
      z = x * s + z * c;
      x = t;
    }
    const k = min(1, dt * (3 + 5 * a.skill));
    b.ix += (x - b.ix) * k;
    b.iz += (z - b.iz) * k;
  }
  seek(b) {
    const E = b.D * STICK * 0.97;
    let best = null, bv = 0;
    const r = min(75, 5 + b.D * 6.5);
    const f = (it2) => {
      if (it2.s > E || it2.s < b.D * 0.05 || it2.par != null && b.D < 1.6 || b.ai.bad && b.ai.bad.includes(it2)) return;
      const d = hyp(it2.x - b.x, it2.z - b.z);
      if (d > r || TYPES[it2.t].col === "n") return;
      const v = it2.s * it2.s / (d + b.D * 0.9 + 0.4) * (0.6 + this.R() * 0.8);
      if (v > bv && coast(it2.x, it2.z) + b.R * 0.4 < -2) {
        bv = v;
        best = it2;
      }
    };
    this.near(b.x, b.z, min(r, 14 + b.D * 3), f);
    if (!best && r > 14) this.near(b.x, b.z, r, f);
    if (b.D > 1.8) {
      for (const m of this.w.movers) if (m.alive) f(m);
    }
    return best;
  }
  // ---- people, animals and traffic
  move(dt) {
    for (const it2 of this.w.movers) {
      if (!it2.alive) continue;
      const m = it2.mv;
      if (m.kind === "car") {
        const p = m.L[m.n], dx2 = p[0] - it2.x, dz2 = p[1] - it2.z, d2 = hyp(dx2, dz2);
        if (d2 < 4) {
          m.n = (m.n + 1) % 4;
          continue;
        }
        let sp2 = m.sp;
        for (const b of this.balls) if (b.alive && b.D > 1 && hyp(b.x - it2.x - dx2 / d2 * 5, b.z - it2.z - dz2 / d2 * 5) < b.R + 3) sp2 = 0;
        const a2 = Math.atan2(dx2, dz2);
        let t2 = a2 - it2.yaw;
        t2 = ((t2 + PI) % (2 * PI) + 2 * PI) % (2 * PI) - PI;
        it2.yaw += clamp(t2, -dt * 1.6, dt * 1.6);
        it2.x += sin(it2.yaw) * sp2 * dt;
        it2.z += cos(it2.yaw) * sp2 * dt;
        it2.y = height(it2.x, it2.z);
        continue;
      }
      let thr = null, td = 1e9;
      if ((it2.i + (this._rg || 0) & 7) === 0 || m.pan > 0) {
        for (const b of this.balls) if (b.alive && b.D * STICK > it2.s * 0.9) {
          const d2 = hyp(b.x - it2.x, b.z - it2.z) - b.R;
          if (d2 < 3.5 + b.D * 0.9 && d2 < td) {
            td = d2;
            thr = b;
          }
        }
      }
      if (thr) {
        if (m.pan <= 0 && !thr.bot) this.emit("scare", { it: it2 });
        m.pan = 1.6;
        const dx2 = it2.x - thr.x, dz2 = it2.z - thr.z, l = hyp(dx2, dz2) || 1;
        m.tx = it2.x + dx2 / l * 9;
        m.tz = it2.z + dz2 / l * 9;
      }
      m.pan -= dt;
      m.w -= dt;
      const pan = m.pan > 0, dx = m.tx - it2.x, dz = m.tz - it2.z, d = hyp(dx, dz);
      if (d < 0.4) {
        if (m.w <= 0) {
          m.tx = m.x0 + (m.x1 - m.x0) * this.R();
          m.tz = m.z0 + (m.z1 - m.z0) * this.R();
          if (hyp(m.tx - it2.x, m.tz - it2.z) > 22) {
            m.tx = it2.x + (m.tx - it2.x) * 0.4;
            m.tz = it2.z + (m.tz - it2.z) * 0.4;
          }
          m.w = this.R() * 3;
        }
        m.go = 0;
        continue;
      }
      if (!pan && m.w > 0 && d < 1) {
        m.go = 0;
        continue;
      }
      const sp = m.sp * (pan ? 2.7 : 1);
      const a = Math.atan2(dx, dz);
      let t = a - it2.yaw;
      t = ((t + PI) % (2 * PI) + 2 * PI) % (2 * PI) - PI;
      it2.yaw += clamp(t, -dt * 7, dt * 7);
      let nx = it2.x + sin(it2.yaw) * sp * dt, nz = it2.z + cos(it2.yaw) * sp * dt;
      if (coast(nx, nz) > -4 || (it2.i + (this._rg || 0) & 3) === 0 && this.solid(nx, nz)) {
        m.tx = m.hx;
        m.tz = m.hz;
        it2.yaw += 2.2;
        m.w = 0;
      } else {
        it2.x = nx;
        it2.z = nz;
      }
      it2.y = height(it2.x, it2.z);
      m.go = sp;
      m.ph += sp * dt * (m.kind === "hop" ? 4.2 : 5);
    }
  }
  solid(x, z) {
    let h = false;
    this.near(x, z, 0.1, (it2) => {
      if (it2.hy > 0.45 && it2.s > 0.9) {
        const t = TYPES[it2.t], c = cos(it2.yaw), s = sin(it2.yaw), a = x - it2.x, b = z - it2.z, k = t.col === "t";
        if (Math.abs(a * c - b * s) < (k ? t.tr : it2.hx) + 0.2 && Math.abs(a * s + b * c) < (k ? t.tr : it2.hz) + 0.2) h = true;
      }
    });
    return h;
  }
};

// ../game/js/items.js
var PG = [0, 49, 129, 279, 549];
var it = (k, id, name, r, c, o = {}) => ({ k, id, name, r, c, g: c ? Math.max(9, Math.ceil(c / 15)) : r && !o.road ? PG[r] : 0, ...o });
var ch = (id, name, r, c, say, o) => it("ch", id, name, r, c, { m: "c_" + id, say, ...o });
var CHARS = [ch("cat", "Cat", 0, 0, "Hates water. Loves pizza."), ch("dog", "Dog", 0, 0, "Good boy, bad driver."), ch("chick", "Chick", 0, 0, "Just hatched, already rolling."), ch("pig", "Pig", 1, 300, "Will roll for snacks."), ch("bunny", "Bunny", 1, 300, "Hops even inside a ball."), ch("cow", "Cow", 1, 350, "Seen spinning. No comment."), ch("monkey", "Monkey", 1, 350, "Stole the capsule."), ch("parrot", "Parrot", 1, 400, "Repeats every bump."), ch("robot", "Robot", 2, 800, "Battery: 3%."), ch("eleph", "Elephant", 2, 800, "Never forgets who ate him."), ch("pirate", "Pirate", 2, 900, "Looking for the golden coin."), ch("skel", "Skeleton", 2, 900, "You can hear him rattle."), ch("tiger", "Tiger", 2, 950, "Stripes make you faster."), ch("knight", "Knight", 3, 1700, "Dressed for the wrong job."), ch("alien", "Alien", 3, 1800, "Calls this a small ship."), ch("ghost", "Ghost", 3, 1900, "Could leave. Stays for fun."), ch("vamp", "Vampire", 3, 2e3, "Only rolls in daylight."), ch("lion", "Lion", 4, 3600, "King of the roll."), ch("astro", "Astronaut", 4, 4e3, "One small roll.")];
var cap = (id, name, a, b, p, r, c, o) => it("cap", id, name, r, c, { a, b, p, ...o });
var CAPS = [
  cap("mint", "Mint", "#2fe0b0", "#dffdf4", 0, 0, 0),
  cap("cherry", "Cherry", "#ff4d6d", "#ffe9ee", 0, 0, 0),
  cap("sunny", "Sunny", "#ffc928", "#fff8df", 0, 0, 0),
  cap("berry", "Blueberry", "#4f7bff", "#e5ecff", 0, 1, 250),
  cap("grape", "Grape", "#a45bff", "#f2e7ff", 0, 1, 250),
  cap("peach", "Peach ring", "#ff9155", "#ffe9d9", 1, 1, 350),
  cap("melon", "Watermelon", "#1fae57", "#ff6a7e", 2, 2, 700),
  cap("bee", "Bumble", "#ffc21a", "#2b2440", 3, 2, 700),
  cap("ocean", "Deep sea", "#0aa5d8", "#bff6ff", 4, 2, 900),
  cap("disco", "Disco", "#ff5fd2", "#7ee7ff", 5, 3, 1600),
  cap("lava", "Lava", "#ff4a12", "#ffd23d", 6, 3, 1800),
  cap("gold", "Solid gold", "#f0a800", "#fff0b0", 7, 4, 3500),
  cap("galaxy", "Galaxy", "#5b2bff", "#ff7ad9", 8, 4, 4e3),
  cap("honey", "Honey pot", "#ffab1f", "#fff1b8", 9, 2, 0),
  cap("sakura", "Sakura", "#ff8fc0", "#fff0f6", 10, 2, 0),
  cap("ice", "Ice crystal", "#6fdcff", "#f2fdff", 11, 3, 0),
  cap("neon", "Neon city", "#19f0ff", "#ff2fd0", 12, 3, 0),
  cap("storm", "Thunder", "#5b7bff", "#f6fbff", 13, 3, 0),
  cap("holo", "Hologram", "#8affea", "#ff9cf5", 14, 4, 0),
  cap("void", "Black hole", "#1a0836", "#ff8a3d", 15, 4, 0),
  cap("slime", "Slime", "#7dff3a", "#d9ffb0", 16, 1, 0, { road: 10 }),
  cap("royal", "Royal", "#7a1fd0", "#ffd34d", 17, 4, 0, { road: 50 })
];
var tr = (id, name, ca, cb, r, c, o) => it("tr", id, name, r, c, { ca, cb, st: 0, ...o });
var TRAILS = [
  tr("milk", "Milk", "#ffffff", "#dff6ff", 0, 0),
  tr("mint", "Mint", "#2fe0b0", "#ffffff", 0, 0),
  tr("sun", "Sunbeam", "#ffc928", "#fff3c4", 1, 250),
  tr("berry", "Berry", "#5b7bff", "#d9e0ff", 1, 250),
  tr("candy", "Candy cane", "#ff6fae", "#ffffff", 1, 300, { st: 2 }),
  tr("fire", "Fire", "#ff5a1f", "#ffd23d", 2, 800, { st: 1, pt: 5 }),
  tr("toxic", "Slime", "#7dff3a", "#0fb36b", 2, 800, { st: 5, pt: 8 }),
  tr("night", "Midnight", "#3b1fa8", "#ff7ad9", 3, 1500, { st: 3, pt: 1 }),
  tr("rain", "Rainbow", "#ff5f5f", "#5f8bff", 4, 3200, { st: 8, rain: 1, pt: 1 }),
  tr("petal", "Petals", "#ff9cc8", "#fff0f7", 2, 0, { st: 0, pt: 4 }),
  tr("pixel", "Pixels", "#2fe0ff", "#7a4dff", 2, 0, { st: 6, pt: 10 }),
  tr("frost", "Frost", "#9fe8ff", "#ffffff", 3, 0, { st: 7, pt: 7 }),
  tr("volt", "Lightning", "#ffe94a", "#ffffff", 3, 0, { st: 4, pt: 6 }),
  tr("music", "Encore", "#ff4fd8", "#4fd8ff", 3, 0, { st: 2, pt: 9 }),
  tr("phoenix", "Phoenix", "#ff2f1f", "#ffd84a", 4, 0, { st: 1, pt: 5, wide: 1.35 }),
  tr("comet", "Comet", "#7ab8ff", "#ffffff", 4, 0, { st: 3, pt: 1, wide: 1.25 }),
  tr("paw", "Paw prints", "#ffb36b", "#fff0dd", 1, 0, { st: 9, pt: 11, road: 5 })
];
var au = (id, name, r, c, o) => it("au", id, name, r, c, o);
var AURAS = [au("none", "None", 0, 0, { a: 0, ca: "#ffffff" }), au("spark", "Sparkle", 1, 450, { a: 0, pt: 1, ca: "#ffe27a", n: 9 }), au("bub", "Bubbles", 1, 450, { a: 0, pt: 8, ca: "#a8ecff", n: 8, up: 1 }), au("heart", "Sweetheart", 2, 0, { a: 0, pt: 3, ca: "#ff5f8f", n: 9, up: 1 }), au("petal", "Cherry blossom", 2, 0, { a: 0, pt: 4, ca: "#ffb0d4", n: 11 }), au("snow", "Snow globe", 2, 0, { a: 12, pt: 7, ca: "#c8f2ff", n: 12 }), au("flame", "Inferno", 3, 0, { a: 11, pt: 5, ca: "#ff6a1a", cb: "#ffd84a", n: 10, up: 1 }), au("volt", "High voltage", 3, 0, { a: 13, pt: 6, ca: "#6fb8ff", cb: "#ffffff", n: 5 }), au("ring", "Saturn", 4, 0, { a: 14, pt: 1, ca: "#ffc36b", cb: "#b58bff", n: 6 }), au("royal", "Majesty", 4, 0, { a: 15, pt: 13, ca: "#ffd34d", cb: "#fff6c8", n: 6, up: 1 }), au("note", "Live concert", 2, 0, { a: 0, pt: 9, ca: "#ff6fd8", n: 7, up: 1, road: 20 })];
var bt = (id, name, r, c, o) => it("bt", id, name, r, c, o);
var BITES = [bt("pop", "Pop", 0, 0, { f: 0, ca: "#ffffff" }), bt("conf", "Confetti", 1, 500, { f: 1, ca: "#ffc928", cb: "#ff5f6d" }), bt("love", "Love bite", 2, 0, { f: 2, ca: "#ff5f8f", cb: "#ffd0df" }), bt("fire", "Fireworks", 2, 0, { f: 3, ca: "#ffb01f", cb: "#4fd8ff" }), bt("bolt", "Thunder strike", 3, 0, { f: 4, ca: "#9fc8ff", cb: "#ffffff" }), bt("coins", "Jackpot", 3, 0, { f: 5, ca: "#ffc928", cb: "#fff0b0" }), bt("hole", "Black hole", 4, 0, { f: 6, ca: "#7a2bff", cb: "#ff8a3d" }), bt("ko", "K.O.", 3, 0, { f: 7, ca: "#ff3b4f", cb: "#ffe14a", road: 30 })];

// ../game/js/wire.js
var PV = 3;
var STEP = 1 / 60;
var SNAP = 3;
var MAXP = 20;
var POWS = ["magnet", "rocket", "giant", "shield", "freeze", "double"];
var clamp2 = (v, a, b) => v < a ? a : v > b ? b : v;
var W = class {
  constructor(n = 4096) {
    this.b = new ArrayBuffer(n);
    this.v = new DataView(this.b);
    this.o = 0;
  }
  need(n) {
    if (this.o + n <= this.b.byteLength) return;
    const a = new Uint8Array(Math.max(this.b.byteLength * 2, this.o + n));
    a.set(new Uint8Array(this.b));
    this.b = a.buffer;
    this.v = new DataView(this.b);
  }
  u8(x) {
    this.need(1);
    this.v.setUint8(this.o++, x);
    return this;
  }
  i8(x) {
    this.need(1);
    this.v.setInt8(this.o++, clamp2(Math.round(x), -127, 127));
    return this;
  }
  u16(x) {
    this.need(2);
    this.v.setUint16(this.o, x);
    this.o += 2;
    return this;
  }
  i16(x) {
    this.need(2);
    this.v.setInt16(this.o, clamp2(Math.round(x), -32767, 32767));
    this.o += 2;
    return this;
  }
  u32(x) {
    this.need(4);
    this.v.setUint32(this.o, x);
    this.o += 4;
    return this;
  }
  f32(x) {
    this.need(4);
    this.v.setFloat32(this.o, x);
    this.o += 4;
    return this;
  }
  raw(u) {
    this.need(u.length);
    new Uint8Array(this.b).set(u, this.o);
    this.o += u.length;
    return this;
  }
  out() {
    return new Uint8Array(this.b, 0, this.o);
  }
};
var Rd = class {
  constructor(b) {
    this.v = b instanceof ArrayBuffer ? new DataView(b) : new DataView(b.buffer, b.byteOffset, b.byteLength);
    this.o = 0;
  }
  get left() {
    return this.v.byteLength - this.o;
  }
  u8() {
    return this.v.getUint8(this.o++);
  }
  i8() {
    return this.v.getInt8(this.o++);
  }
  u16() {
    const x = this.v.getUint16(this.o);
    this.o += 2;
    return x;
  }
  i16() {
    const x = this.v.getInt16(this.o);
    this.o += 2;
    return x;
  }
  u32() {
    const x = this.v.getUint32(this.o);
    this.o += 4;
    return x;
  }
  f32() {
    const x = this.v.getFloat32(this.o);
    this.o += 4;
    return x;
  }
};
function putOp(w, a) {
  const k = a[0];
  w.u8(k);
  if (k === 1 || k === 7) w.u16(a[1]);
  else if (k === 4) w.u16(a[1]);
  else if (k === 5) w.u8(a[1]).u16(a[2]);
  else if (k === 6 || k === 8 || k === 9) w.u8(a[1]);
  else if (k === 2) {
    const q = a[2];
    w.u8(a[1]).u16(q.id).u16(a[3] < 0 ? 65535 : a[3]).u8(q.t).i8(q.dx * 127).i8(q.dy * 127).i8(q.dz * 127).i8(q.qx * 127).i8(q.qy * 127).i8(q.qz * 127).i8(q.qw * 127).u8(clamp2(q.er * 20, 0, 255)).u8(clamp2((q.up || 0) * 25, 0, 255));
  } else if (k === 3) {
    const o = a[1];
    w.u16(o.id).u8(o.t).i16(o.x * 100).i16(o.y * 100).i16(o.z * 100).i16(o.vx * 100).i16(o.vy * 100).i16(o.vz * 100).i8(Math.atan2(Math.sin(o.yaw), Math.cos(o.yaw)) * 40).i8(o.sp * 10).u8(o.to ? o.to.i : 255).u8(Math.min(255, Math.max(0, (o.life || 16) - o.a) * 6)).u16(o.src >= 0 ? o.src : 65535);
  }
}
function putBall(w, b) {
  w.u8(b.i).u8((b.ground ? 1 : 0) | (b.prot > 0 ? 2 : 0) | (b.slow > 0 ? 4 : 0) | (b.mega > 0 ? 8 : 0) | (b.dashT > 0 ? 16 : 0) | (b.pow ? 32 : 0)).u8(b.pow ? POWS.indexOf(b.pow) : 0).i16(b.x * 100).i16(b.y * 100).i16(b.z * 100).i16(b.vx * 100).i16(b.vy * 100).i16(b.vz * 100).u16(b.D * 3e3).i8(b.qx * 127).i8(b.qy * 127).i8(b.qz * 127).i8(b.qw * 127);
}
var F = ["x", "y", "z", "vx", "vy", "vz", "D", "qx", "qy", "qz", "qw", "dashT", "dashCd", "jumpCd", "flow", "lift", "lump", "powT", "boost", "prot", "slow", "lostD", "dead", "mega"];
function putMe(w, b) {
  for (const k of F) w.f32(b[k] || 0);
  w.u32(Math.max(0, b.score)).u8((b.alive ? 1 : 0) | (b.ground ? 2 : 0)).u8(b.pow ? POWS.indexOf(b.pow) + 1 : 0).u8(b.slot ? POWS.indexOf(b.slot) + 1 : 0);
}

// srv/room.mjs
var BOTS = 12;
var MIN = 10;
var BREAK = 14;
var NC = CHARS.length;
var NK = CAPS.length;
var NT = TRAILS.length;
var NA = AURAS.length;
var NB = BITES.length;
var ri = (n) => Math.random() * n | 0;
var PV_KINDS = /* @__PURE__ */ new Set(["count", "go", "rush", "eat", "steal", "clash", "guard", "box", "power", "powend", "mega", "burst", "caught", "coin", "scare", "pad", "knock", "dash", "land", "jump", "pop", "spawn"]);
var SIG = TYPES.map((t) => t.id).join();
var Room = class {
  constructor(id = 1, minutes = MIN, bots = BOTS) {
    this.id = id;
    this.min = minutes;
    this.bots = bots;
    this.C = /* @__PURE__ */ new Map();
    this.tick = 0;
    this.round = 0;
    this.open();
  }
  open() {
    setSeed(Date.now() % 1e9 + this.id);
    const s = this.s = this.s || new Sim(7);
    s.reset();
    s.net = null;
    this.round++;
    s.time = s.total = this.min * 60;
    s.growK = 1;
    s.phase = "count";
    s.count = 3.2;
    s.me = null;
    this.rest = 0;
    const people = [...this.C.values()].filter((c) => c.p);
    this.names = [...NAMES].sort(() => Math.random() - 0.5);
    for (const c of people) {
      const b = s.addBall({ bot: false, ...this.look(c.p) });
      b.c = c;
      c.i = b.i;
      c.fresh = true;
    }
    while (s.balls.length < this.bots) this.bot(s.balls.length);
    s.net = [];
    this.meta = null;
  }
  look(p) {
    return { name: p.name, ch: p.ch, ck: p.cap, ct: p.tr, ca: p.au, cb: p.bt, own: p.own, lvl: p.lvl, up: p.up };
  }
  bot(i) {
    const s = this.s, used = new Set(s.balls.filter(Boolean).map((b) => b.name)), name = this.names.find((n) => !used.has(n)) || "Bot " + i;
    return this.put(i, { bot: true, name, ch: ri(NC), ck: ri(NK), ct: ri(NT), ca: Math.random() < 0.35 ? ri(NA) : 0, cb: Math.random() < 0.5 ? ri(NB) : 0, own: POWS, lvl: {} });
  }
  put(i, o) {
    const s = this.s;
    if (i >= s.balls.length) return s.addBall(o);
    const b = s.addBall(o);
    s.balls.pop();
    b.i = i;
    s.balls[i] = b;
    return b;
  }
  // the server restarts when the game is updated: the round, every ball and everything stuck to it is kept
  save() {
    const s = this.s, num = (b) => {
      const o = {};
      for (const k in b) if (typeof b[k] === "number" || typeof b[k] === "boolean" || typeof b[k] === "string" || b[k] === null) o[k] = b[k];
      o.c = void 0;
      return o;
    };
    if (s.phase === "over" || !this.humans) return null;
    return { v: SIG, at: Date.now(), t: s.t, time: s.time, total: s.total, phase: s.phase, count: s.count, rush: s.rush, round: this.round, names: this.names, gone: s.items.filter((i) => !i.alive).map((i) => [i.i, i.back]), boxes: s.w.boxes.map((q) => [q.on ? 1 : 0, q.back]), balls: s.balls.map((b) => ({ ...num(b), own: b.own, lvl: b.lvl, up: b.up, man: !b.bot, tok: b.tok || null, p: b.c && b.c.p || null, stuck: b.stuck })) };
  }
  load(d) {
    if (!d || Date.now() - d.at > 12e4) return false;
    const s = this.s, same = d.v === SIG;
    s.reset();
    s.t = d.t;
    s.time = d.time;
    s.total = d.total;
    s.phase = d.phase;
    s.count = d.count;
    s.rush = d.rush;
    s.me = null;
    this.round = d.round;
    this.names = d.names;
    this.C.clear();
    if (same) {
      for (const [i, b] of d.gone) {
        s.items[i].alive = false;
        s.items[i].back = b;
      }
      d.boxes.forEach(([on, b], i) => {
        const q = s.w.boxes[i];
        if (q) {
          q.on = !!on;
          q.back = b;
        }
      });
    }
    for (const o of d.balls) {
      const { man, p, stuck, ...f } = o, b = s.addBall({ bot: true });
      Object.assign(b, f, { stuck: same ? stuck : [], bot: !man, c: null, out: null, ai: null });
      b.i = s.balls.length - 1;
      if (b.D) s.setD(b, b.D);
      this.brain(b);
      if (man && p) {
        b.away = true;
        const c = { id: "r" + b.i, tok: b.tok, p, q: [], n: 0, gone: Date.now(), i: b.i, send() {
        }, buf: () => 0 };
        b.c = c;
        this.C.set(c.id, c);
      } else b.tok = null;
    }
    s.ev.length = 0;
    s.net = [];
    return true;
  }
  get humans() {
    let n = 0;
    for (const c of this.C.values()) if (c.p) n++;
    return n;
  }
  // ---- people
  join(c, p) {
    const s = this.s;
    c.p = p;
    c.q = [];
    c.n = 0;
    c.warm = false;
    c.seen = Date.now();
    let i = -1, w = 1e9;
    const old = p.tok && s.balls.find((b) => b.tok === p.tok && (!b.c || b.c.gone));
    if (old) {
      if (old.c) this.C.delete(old.c.id);
      i = old.i;
      old.c = c;
      old.bot = false;
      old.away = false;
      old.ai = null;
      old.tok = c.tok = p.tok;
    } else {
      for (const b2 of s.balls) if (b2.bot && !b2.tok && b2.score < w) {
        w = b2.score;
        i = b2.i;
      }
      if (i < 0) i = s.balls.length;
      const b = this.put(i, { bot: false, ...this.look(p) });
      b.c = c;
      b.tok = c.tok;
      if (s.phase === "play") {
        s.setD(b, Math.min(Math.max(s.floor(), START), Math.max(START, (s.top || START) * 0.4)));
        b.y += b.R;
        b.lostD = Math.max(b.D * 1.8, (s.med || 1) * 0.95);
        b.boost = 60;
      }
    }
    c.i = i;
    c.fresh = true;
    this.C.set(c.id, c);
    this.tell(["p", this.card(s.balls[i])], c);
    return true;
  }
  leave(c, keep) {
    const s = this.s, b = s.balls[c.i];
    if (!this.C.has(c.id)) return;
    if (keep && b && b.c === c) {
      c.gone = Date.now();
      b.away = true;
      this.brain(b);
      return;
    }
    this.C.delete(c.id);
    if (b && b.c === c) {
      b.c = null;
      b.tok = null;
      b.away = false;
      b.bot = true;
      this.brain(b);
      b.name = this.names.find((n) => !s.balls.some((o) => o.name === n)) || b.name;
      this.tell(["p", this.card(b)]);
    }
  }
  brain(b) {
    if (!b.ai) b.ai = { t: 0, tx: b.x, tz: b.z, tar: null, mode: "loot", skill: 0.55 + Math.random() * 0.4, nerve: Math.random(), stuck: 0, av: 0, turn: 0 };
  }
  card(b) {
    return [b.i, b.name, b.ch | 0, b.ck | 0, b.ct | 0, b.bot ? 1 : 0, b.ca | 0, b.cb | 0];
  }
  tell(m, not) {
    const t = JSON.stringify(m);
    for (const c of this.C.values()) if (c !== not && !c.gone && c.p) c.send(t);
  }
  input(c, r) {
    const last = r.u32(), n = r.u8();
    c.seen = Date.now();
    const b = this.s.balls[c.i];
    if (b && b.away) {
      b.away = false;
      if (!b.bot) b.ai = null;
    }
    for (let k = 0; k < n; k++) {
      const a = last - n + 1 + k, x = r.i8() / 127, z = r.i8() / 127, t = r.u8();
      if (a > c.n && (!c.q.length || a > c.q[c.q.length - 1].n) && c.q.length < 40) c.q.push({ n: a, x, z, t });
    }
  }
  back(c) {
    const b = this.s.balls[c.i];
    if (b && !b.alive && this.s.phase === "play" && b.dead <= 0) {
      this.s.respawn(b);
      c.hard = true;
    }
  }
  // a player saw the bite on their own screen: what they saw counts, as long as it can be true
  chomp(c, i) {
    const s = this.s, a = s.balls[c.i], b = s.balls[i];
    let ok = false;
    if (a && b && a !== b && s.phase === "play" && a.alive && b.alive && !a.away && s.eff(a) >= s.eff(b) * 1.02 && !s.safe(b)) {
      const d = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z), v = Math.hypot(a.vx - b.vx, a.vz - b.vz);
      if (d < (a.R + b.R) * 1.1 + Math.min(1.2 + a.D * 0.8, v * 0.3) + 0.25) ok = true;
    }
    if (ok) {
      s.eat(a, b);
      this.stats_ = (this.stats_ || 0) + 1;
    } else if (b && b.alive) c.send(JSON.stringify(["miss", i]));
  }
  // ---- one step of the town, 60 times a second
  step() {
    const s = this.s, now = Date.now();
    this.tick++;
    if (s.phase === "over") {
      this.rest -= STEP;
      if (this.rest <= 0) {
        this.open();
        for (const c of this.C.values()) if (c.p && !c.gone) c.fresh = true;
      }
    } else {
      for (const c of this.C.values()) {
        if (!c.p) continue;
        if (c.gone) {
          if (now - c.gone > 45e3) this.leave(c);
          continue;
        }
        const b = s.balls[c.i];
        if (!b) continue;
        if (now - c.seen > 2600 && !b.away) {
          b.away = true;
          this.brain(b);
          c.q.length = 0;
          c.warm = false;
        }
        if (b.away) continue;
        if (!c.warm) {
          if (c.q.length < 3) {
            b.ix = b.iz = 0;
            if (c.n) c.n++;
            continue;
          }
          c.warm = true;
        }
        const take = (q) => {
          c.n = q.n;
          b.ix = q.x;
          b.iz = q.z;
          if (q.t & 2) s.jump(b);
          if (q.t & 1) s.dash(b);
          if (q.t & 4) s.use(b);
        };
        if (c.q.length) take(c.q.shift());
        else c.n++;
        if (c.q.length > 9) {
          const q = c.q.shift();
          take(q);
        }
      }
      for (const b of s.balls) if (!b.alive && !b.bot && !b.away && b.dead <= 0) {
        b.wait = (b.wait || 0) + STEP;
        if (b.wait > 9) {
          b.wait = 0;
          s.respawn(b);
          if (b.c) b.c.hard = true;
        }
      } else b.wait = 0;
      s.step(STEP);
      this.events();
      if (s.phase === "over") this.rest = BREAK;
    }
    if (this.tick % SNAP === 0) this.snap();
    if (this.tick % 60 === 0) this.scores();
  }
  events() {
    const s = this.s;
    for (const e of s.ev) {
      const k = e.k;
      if (k === "over") {
        this.tell(["over", s.balls.map((b) => [b.score, b.eats, Math.round(b.maxD * 100) / 100, b.deaths])]);
        continue;
      }
      if (!PV_KINDS.has(k)) continue;
      const own = e.b && e.b.c;
      const m = ["e", k, e.b ? e.b.i : -1];
      if (k === "count") m.push(e.n);
      else if (k === "eat") m.push(e.o.i, e.p, e.king ? 1 : 0, Math.round((e.g || 0) * 1e3) / 1e3);
      else if (k === "steal") m.push(e.o.i, e.p);
      else if (k === "clash" || k === "guard") m.push(e.o.i);
      else if (k === "box") m.push(s.w.boxes.indexOf(e.q), POWS.indexOf(e.p));
      else if (k === "power" || k === "powend") m.push(POWS.indexOf(e.p));
      else if (k === "burst" || k === "mega") m.push(e.p);
      else if (k === "scare") m.push(e.it.i);
      else if (k === "knock") m.push(e.t, Math.round(e.x * 10) / 10, Math.round(e.y * 10) / 10, Math.round(e.z * 10) / 10);
      else if (k === "land") m.push(Math.round(e.v * 10) / 10);
      if (k === "coin" || k === "caught") {
        if (own) own.send(JSON.stringify(m));
        continue;
      }
      const predicted = k === "land" || k === "jump" || k === "pop" || k === "pad" || k === "dash" || k === "power" || k === "powend" || k === "knock", t = JSON.stringify(m);
      if (k === "eat" && e.o.c) e.o.c.hard = true;
      if (k === "burst" && own) own.hard = true;
      for (const c of this.C.values()) {
        if (!c.p || c.gone) continue;
        if (predicted && own === c) continue;
        const a = s.balls[c.i];
        if ((predicted || k === "scare" || k === "clash" || k === "guard") && a) {
          const o = e.b || e.it;
          if (Math.hypot(o.x - a.x, o.z - a.z) > a.D * 5 + 18 || e.b && e.b.D < a.D * 0.15) continue;
        }
        c.send(t);
      }
    }
    s.ev.length = 0;
  }
  scores() {
    const s = this.s;
    this.tell(["s", Math.round(s.time), s.balls.map((b) => b.score), this.humans]);
  }
  // ---- what each screen needs to know, 20 times a second
  snap() {
    const s = this.s, ops = new W(2048);
    let no = 0;
    for (const a of s.net) {
      putOp(ops, a);
      no++;
    }
    s.net.length = 0;
    const O = ops.out(), M = s.w.movers, sn = this.tick / SNAP | 0;
    for (const c of this.C.values()) {
      if (!c.p || c.gone) continue;
      if (c.buf && c.buf() > 9e4) {
        c.skip = (c.skip || 0) + 1;
        if (c.skip > 40) c.fresh = true;
        if (c.skip) c.lag = true;
      }
      if (c.lag) {
        if (c.buf() < 4e3) {
          c.lag = false;
          c.skip = 0;
          c.fresh = true;
        } else continue;
      }
      const b = s.balls[c.i];
      if (!b) continue;
      if (c.fresh) {
        c.fresh = false;
        c.hard = false;
        c.send(JSON.stringify(this.hello(c)));
        c.send(this.full());
        c.n = c.n || 0;
      }
      const w = new W(900 + O.length);
      w.u8(1).u32(this.tick).f32(s.time).u32(c.n).u8((c.hard ? 1 : 0) | (s.phase === "count" ? 2 : 0)).u8(Math.min(255, c.q.length));
      c.hard = false;
      putMe(w, b);
      let at = w.o, n = 0;
      w.u8(0);
      for (const o of s.balls) {
        if (o === b || !o.alive) continue;
        const d = Math.hypot(o.x - b.x, o.z - b.z);
        if (d > 34 + b.D * 5 + o.D * 4 && (sn + o.i) % 5) continue;
        putBall(w, o);
        n++;
      }
      w.v.setUint8(at, n);
      at = w.o;
      n = 0;
      w.u8(0);
      for (let i = sn % 5; i < M.length; i += 5) {
        const m = M[i];
        if (!m.alive) continue;
        if (Math.hypot(m.x - b.x, m.z - b.z) > 55 + b.D * 4 && ((sn / 5 | 0) + i) % 4) continue;
        w.u8(i).i16(m.x * 250).i16(m.z * 250).i8(Math.atan2(Math.sin(m.yaw), Math.cos(m.yaw)) * 40).u8(Math.min(255, (m.mv.kind === "car" ? this.carSp(m) : m.mv.go || 0) * 25));
        n++;
      }
      w.v.setUint8(at, n);
      w.u16(no).raw(O);
      c.send(w.out());
    }
  }
  carSp(m) {
    const d = m.px == null ? 0 : Math.hypot(m.x - m.px, m.z - m.pz) / STEP;
    return Math.min(8, d);
  }
  hello(c) {
    const s = this.s;
    return ["in", { i: c.i, tok: c.tok, r: this.round, ph: s.phase, time: s.time, total: s.total, rush: s.rush ? 1 : 0, cnt: s.count, rest: this.rest, b: s.balls.map((b) => [...this.card(b), b.score, b.eats, b.maxD, b.alive ? 1 : 0]), n: this.humans }];
  }
  full() {
    const s = this.s, w = new W(16384);
    w.u8(3).u32(this.tick);
    const at = w.o;
    w.u32(0);
    let n = 0;
    const op = (a) => {
      putOp(w, a);
      n++;
    };
    for (const it2 of s.items) if (!it2.alive) op([1, it2.i]);
    s.w.boxes.forEach((q, i) => {
      if (!q.on) op([8, i]);
    });
    for (const b of s.balls) if (b.alive) for (const k of b.stuck) op([2, b.i, k, -1]);
    for (const o of s.loose) op([3, o]);
    w.v.setUint32(at, n);
    const B = s.balls.filter((b) => b.alive);
    w.u8(B.length);
    for (const b of B) putBall(w, b);
    const M = s.w.movers;
    w.u8(M.length);
    M.forEach((m, i) => w.u8(i).i16(m.x * 250).i16(m.z * 250).i8(Math.atan2(Math.sin(m.yaw), Math.cos(m.yaw)) * 40).u8(Math.min(255, (m.mv.go || 0) * 25)));
    return w.out();
  }
};

// srv/main.mjs
var PORT = +process.env.PORT || 3290;
var DEV = process.env.GLOMPERS_STATIC;
var ROOMS = +process.env.GLOMPERS_ROOMS || 4;
var started = Date.now();
var rooms = [new Room(1, +process.env.GLOMPERS_MIN || 10)];
var DIR = process.env.STATE_DIRECTORY || process.env.GLOMPERS_STATE || "";
try {
  if (DIR) {
    const f = path.join(DIR, "town.json");
    for (const [i, d] of JSON.parse(fs.readFileSync(f, "utf8")).entries()) {
      if (i) rooms.push(new Room(i + 1, rooms[0].min));
      rooms[i].load(d);
    }
    fs.unlinkSync(f);
  }
} catch (e) {
}
var ids = 1;
var total = 0;
var worst = 0;
var load = 0;
var clean = (s) => String(s ?? "").normalize("NFKC").replace(/[^\p{L}\p{N} _.\-!?]/gu, "").replace(/\s+/g, " ").trim().slice(0, 12) || "Player";
var int = (v, n) => Number.isInteger(v) && v >= 0 && v < n ? v : 0;
var profile = (o) => {
  const own = Array.isArray(o.own) ? o.own.filter((k) => POWS.includes(k)).slice(0, 6) : [], lvl = {};
  for (const k of POWS) lvl[k] = Math.min(3, Math.max(1, (o.lvl && +o.lvl[k]) | 0 || 1));
  const up = {};
  for (const k of ["speed", "start", "dash"]) up[k] = Math.min(8, Math.max(0, (o.up && +o.up[k]) | 0));
  return { up, name: clean(o.name), ch: int(o.ch, 64), cap: int(o.cap, 64), tr: int(o.tr, 64), au: int(o.au, 64), bt: int(o.bt, 64), own: own.length ? own : ["magnet", "rocket", "giant"], lvl, tok: typeof o.tok === "string" && /^[\w-]{16,40}$/.test(o.tok) ? o.tok : null };
};
var info = () => ({ ok: true, players: rooms.reduce((n, r) => n + r.humans, 0), rooms: rooms.length, left: Math.round(rooms[0].s.time), round: rooms[0].round, load: +load.toFixed(3), worst: +worst.toFixed(1), up: Math.round((Date.now() - started) / 1e3), total });
var TY = { html: "text/html; charset=utf-8", js: "text/javascript", css: "text/css", json: "application/json", webp: "image/webp", mp3: "audio/mpeg", bin: "application/octet-stream", png: "image/png", svg: "image/svg+xml", webmanifest: "application/manifest+json", woff2: "font/woff2" };
var srv = http.createServer((q, s) => {
  const u = new URL(q.url, "http://x").pathname.replace(/^\/srv\b/, "") || "/";
  if (u === "/saude") {
    s.writeHead(200, { "content-type": "application/json", "cache-control": "no-store" });
    s.end(JSON.stringify(info()));
    return;
  }
  if (DEV) {
    const f = path.normalize(path.join(DEV, u === "/" ? "index.html" : decodeURIComponent(u)));
    if (f.startsWith(path.resolve(DEV)) && fs.existsSync(f) && fs.statSync(f).isFile()) {
      s.writeHead(200, { "content-type": TY[f.split(".").pop()] || "application/octet-stream", "cache-control": "no-store" });
      fs.createReadStream(f).pipe(s);
      return;
    }
  }
  s.writeHead(404);
  s.end();
});
var OK = /^https:\/\/((www\.)?glompers\.com|glompers\.[\d-]+\.sslip\.io|localhost)$|^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$|^(capacitor|ionic):\/\/localhost$/;
var wss = new import_websocket_server.default({ noServer: true, maxPayload: 2048, perMessageDeflate: false });
var byIp = /* @__PURE__ */ new Map();
srv.on("upgrade", (q, sock, head) => {
  const u = new URL(q.url, "http://x").pathname, ip = String(q.headers["x-forwarded-for"] || q.socket.remoteAddress || "").split(",").pop().trim(), o = q.headers.origin;
  if (!/^(\/srv)?\/ws$/.test(u) || o && !OK.test(o) || (byIp.get(ip) || 0) >= 24 || wss.clients.size >= 400) {
    sock.destroy();
    return;
  }
  sock.setNoDelay(true);
  wss.handleUpgrade(q, sock, head, (ws) => {
    byIp.set(ip, (byIp.get(ip) || 0) + 1);
    ws.on("close", () => {
      const n = byIp.get(ip) - 1;
      n > 0 ? byIp.set(ip, n) : byIp.delete(ip);
    });
    talk(ws);
  });
});
function talk(ws) {
  const c = { id: ids++, tok: null, p: null, q: [], n: 0, send: (d) => {
    if (ws.readyState === 1) ws.send(d);
  }, buf: () => ws.bufferedAmount };
  let room = null, n = 0, t0 = Date.now();
  const late = setTimeout(() => {
    if (!room) ws.close();
  }, 8e3);
  ws.alive = true;
  ws.on("pong", () => {
    ws.alive = true;
  });
  ws.on("message", (d, bin) => {
    const now = Date.now();
    if (now - t0 > 1e3) {
      n = 0;
      t0 = now;
    }
    if (++n > 90) {
      ws.close(1008);
      return;
    }
    try {
      if (bin) {
        if (room && d.length >= 6 && d[0] === 2) {
          const r = new Rd(d);
          r.u8();
          room.input(c, r);
        }
        return;
      }
      const m = JSON.parse(d.toString());
      if (!Array.isArray(m)) return;
      if (m[0] === "hi" && !room) {
        const o = m[1] || {};
        if (o.v !== PV) {
          c.send(JSON.stringify(["no", "version"]));
          ws.close();
          return;
        }
        const p = profile(o);
        room = p.tok && rooms.find((r) => r.s.balls.some((b) => b.tok === p.tok)) || rooms.find((r) => r.humans < MAXP);
        if (!room) {
          if (rooms.length >= ROOMS) {
            c.send(JSON.stringify(["no", "full"]));
            ws.close();
            return;
          }
          rooms.push(room = new Room(rooms.length + 1, rooms[0].min));
        }
        clearTimeout(late);
        c.tok = randomBytes(15).toString("base64url");
        if (!room.humans && (room.asleep || 0) > 20) room.open();
        room.asleep = 0;
        total++;
        room.join(c, p);
      } else if (m[0] === "back" && room) room.back(c);
      else if (m[0] === "chomp" && room && Number.isInteger(m[1])) room.chomp(c, m[1]);
      else if (m[0] === "bye" && room) {
        room.leave(c, false);
        room = null;
        ws.close();
      }
    } catch (e) {
      ws.close(1007);
    }
  });
  ws.on("close", (e) => {
    clearTimeout(late);
    if (room) room.leave(c, true);
  });
  ws.on("error", () => {
  });
}
setInterval(() => {
  for (const w of wss.clients) {
    if (!w.alive) {
      w.terminate();
      continue;
    }
    w.alive = false;
    w.ping();
  }
}, 15e3).unref();
var next = performance.now();
function loop() {
  const a = performance.now();
  let k = 0;
  while (next <= a && k < 6) {
    for (const r of rooms) {
      if (r.humans) r.step();
      else r.asleep = (r.asleep || 0) + STEP;
    }
    next += STEP * 1e3;
    k++;
  }
  if (a - next > 250) next = a;
  const t = performance.now() - a;
  load += (t / Math.max(1, k) / (STEP * 1e3) - load) * 0.01;
  worst = Math.max(worst * 0.9999, t);
  for (let i = rooms.length - 1; i > 0; i--) if (!rooms[i].humans && rooms[i].asleep > 120) rooms.splice(i, 1);
  setTimeout(loop, Math.max(0, next - performance.now()));
}
loop();
srv.listen(PORT, "127.0.0.1", () => console.log("glompers on", PORT));
for (const s of ["SIGTERM", "SIGINT"]) process.on(s, () => {
  try {
    if (DIR) {
      const a = rooms.map((r) => r.save()).filter(Boolean);
      if (a.length) fs.writeFileSync(path.join(DIR, "town.json"), JSON.stringify(a));
    }
  } catch (e) {
  }
  for (const w of wss.clients) w.close(1012);
  setTimeout(() => process.exit(0), 150);
});
