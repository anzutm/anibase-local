(function () {
    'use strict';

    const MAX_LAYERS = 64;
    const FALLBACK_POSTER = '/static/img/arcana.jpg';
    const LOAD_CONCURRENCY = 5;
    const MIPMAP_THROTTLE_MS = 160;

    const VERT_SRC = `#version 300 es
precision highp float;

layout(location = 0) in vec2 aQuad;
layout(location = 1) in vec4 aInst; // x: worldX, y: worldY, z: layerIdx, w: flags (bit0=focused, hover in fract)

uniform vec2 uRes;
uniform vec2 uCam;
uniform vec2 uTile;
uniform float uZoom;
uniform float uFocusT;
uniform float uFocusBoost;

out vec2 vUv;
out float vLayer;
out float vHover;
out float vFocused;
out vec2 vNdc;

void main() {
    float layerIdx = aInst.z;
    float focused = step(1.5, aInst.w);
    float hover = clamp(aInst.w - focused * 2.0, 0.0, 1.0);

    float scale = 1.0 + hover * 0.032 + focused * uFocusBoost * uFocusT;
    vec2 local = (aQuad - 0.5) * uTile * scale;
    vec2 world = aInst.xy + local;
    vec2 view = (world - uCam) * uZoom;

    vec2 ndc = (view / (uRes * 0.5));
    ndc.y = -ndc.y;

    gl_Position = vec4(ndc, 0.0, 1.0);
    vUv = aQuad;
    vLayer = layerIdx;
    vHover = hover;
    vFocused = focused;
    vNdc = ndc;
}
`;

    const FRAG_SRC = `#version 300 es
precision highp float;
precision highp sampler2DArray;

uniform sampler2DArray uTex;
uniform float uReady[64];
uniform float uFocusT;
uniform vec3 uSurfaceColor;
uniform vec3 uAccentColor;

in vec2 vUv;
in float vLayer;
in float vHover;
in float vFocused;
in vec2 vNdc;

out vec4 fragColor;

float roundedBoxSdf(vec2 p, vec2 b, float r) {
    vec2 q = abs(p) - b + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main() {
    // 2:3 poster rounded corners in UV space
    vec2 p = (vUv - 0.5) * vec2(1.0, 1.5);
    float d = roundedBoxSdf(p, vec2(0.5, 0.75), 0.055);
    float mask = 1.0 - smoothstep(-0.006, 0.006, d);
    if (mask <= 0.001) discard;

    int idx = clamp(int(vLayer + 0.5), 0, 63);
    float ready = uReady[idx];

    vec3 texCol = (ready > 0.001)
        ? texture(uTex, vec3(vUv, vLayer)).rgb
        : uSurfaceColor;

    vec3 baseCol = mix(uSurfaceColor, texCol, smoothstep(0.0, 1.0, ready));

    // Gentle edge vignette + strong focus dimming so zoomed poster stands out cleanly
    float vig = 1.0 - smoothstep(0.65, 1.55, length(vNdc)) * 0.22;
    float focusDim = mix(1.0, mix(0.16, 1.04, vFocused), uFocusT);
    vec3 col = baseCol * vig * focusDim;

    // Subtle inner rim on hover / focus
    float border = smoothstep(-0.014, -0.003, d) * mask;
    vec3 rimCol = mix(vec3(1.0), uAccentColor, max(vHover, vFocused) * 0.85);
    float rimAlpha = mix(0.08, 0.42, max(vHover, vFocused));
    col = mix(col, rimCol, border * rimAlpha);

    fragColor = vec4(col, mask);
}
`;

    function parseCssColorRgb(cssVal, fallback) {
        if (!cssVal) return fallback;
        const s = String(cssVal).trim();
        if (s.startsWith('#')) {
            const hex = s.slice(1);
            if (hex.length === 6) {
                return [
                    parseInt(hex.slice(0, 2), 16) / 255,
                    parseInt(hex.slice(2, 4), 16) / 255,
                    parseInt(hex.slice(4, 6), 16) / 255,
                ];
            }
        }
        const m = s.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)/i);
        if (m) {
            return [Number(m[1]) / 255, Number(m[2]) / 255, Number(m[3]) / 255];
        }
        return fallback;
    }

    function compileShader(gl, type, source) {
        const shader = gl.createShader(type);
        if (!shader) return null;
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
            console.warn('Studio WebGL2 shader compile error:', gl.getShaderInfoLog(shader));
            gl.deleteShader(shader);
            return null;
        }
        return shader;
    }

    function createProgram(gl, vertSrc, fragSrc) {
        const vs = compileShader(gl, gl.VERTEX_SHADER, vertSrc);
        const fs = compileShader(gl, gl.FRAGMENT_SHADER, fragSrc);
        if (!vs || !fs) return null;
        const prog = gl.createProgram();
        gl.attachShader(prog, vs);
        gl.attachShader(prog, fs);
        gl.linkProgram(prog);
        gl.deleteShader(vs);
        gl.deleteShader(fs);
        if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
            console.warn('Studio WebGL2 program link error:', gl.getProgramInfoLog(prog));
            gl.deleteProgram(prog);
            return null;
        }
        return prog;
    }

    function pickLayerIndex(gx, gy, count) {
        if (count <= 1) return 0;
        // Coprime linear hash so adjacent tiles show distinct posters even for small catalogs
        const raw = gx * 7 + gy * 13 + Math.floor(gy / 2) * 3;
        return ((raw % count) + count) % count;
    }

    window.AniBaseStudioCanvas = function createStudioCanvas(options) {
        const canvas = options.canvas;
        const stage = options.stage;
        const onHover = typeof options.onHover === 'function' ? options.onHover : null;
        const onSelect = typeof options.onSelect === 'function' ? options.onSelect : null;
        const onCloseFocus = typeof options.onCloseFocus === 'function' ? options.onCloseFocus : null;
        const reducedMotion = Boolean(options.reducedMotion);

        if (!canvas || !stage) return null;

        let gl = canvas.getContext('webgl2', {
            alpha: false,
            antialias: true,
            depth: false,
            stencil: false,
            powerPreference: 'default',
            preserveDrawingBuffer: false,
        });
        if (!gl) return null;

        // GPU handles
        let program = null;
        let vao = null;
        let quadBuf = null;
        let instBuf = null;
        let texArray = null;
        let uniforms = {};

        // Offscreen 2D cropper for exact 2:3 cover fit
        const cropCanvas = document.createElement('canvas');
        const cropCtx = cropCanvas.getContext('2d', { alpha: false });

        // State
        let items = [];
        let lastItemsSig = '';
        let layerCount = 0;
        let layerW = 480;
        let layerH = 720;
        const readyVals = new Float32Array(MAX_LAYERS);
        const readyTargets = new Float32Array(MAX_LAYERS);
        let loadGen = 0;
        let mipmapDirty = false;
        let lastMipmapTime = 0;
        let mipmapTimer = 0;

        let active = false;
        let destroyed = false;
        let contextLost = false;
        let rafId = 0;
        let lastFrameTime = 0;

        // Viewport & tile metrics (CSS pixels)
        let viewW = 1;
        let viewH = 1;
        let dpr = 1;
        let tileW = 196;
        let tileH = 294;
        let strideX = 222;
        let strideY = 320;

        // Camera & physics
        let camX = 0;
        let camY = 0;
        let velX = 0;
        let velY = 0;
        let zoom = 1.0;

        // Pointer & drag
        let isDragging = false;
        let pointerId = null;
        let dragStartX = 0;
        let dragStartY = 0;
        let dragLastX = 0;
        let dragLastY = 0;
        let dragMoved = 0;
        let pointerInside = false;
        let pointerX = 0;
        let pointerY = 0;

        // Hover & Focus
        let hoveredCell = null; // { gx, gy, layerIdx }
        let hoverEnergy = 0;
        let lastHoveredItemIdx = -1;
        let focusedCell = null; // { gx, gy, layerIdx, item }
        let focusT = 0;
        let focusTarget = 0;

        // Dynamic instance buffer (max 18x14 visible tiles)
        let instCapacity = 256;
        let instData = new Float32Array(instCapacity * 4);

        // Theme colors synced from CSS variables
        let canvasRgb = [0.016, 0.024, 0.027];
        let surfaceRgb = [0.043, 0.055, 0.067];
        let accentRgb = [0.376, 0.647, 0.980];

        function syncThemeColors() {
            const styles = getComputedStyle(document.documentElement);
            canvasRgb = parseCssColorRgb(styles.getPropertyValue('--v2-canvas'), canvasRgb);
            surfaceRgb = parseCssColorRgb(styles.getPropertyValue('--v2-surface'), surfaceRgb);
            accentRgb = parseCssColorRgb(styles.getPropertyValue('--v2-accent-bright'), accentRgb);
        }

        function initGLResources() {
            if (!gl || contextLost) return false;
            program = createProgram(gl, VERT_SRC, FRAG_SRC);
            if (!program) return false;

            uniforms = {
                uRes: gl.getUniformLocation(program, 'uRes'),
                uCam: gl.getUniformLocation(program, 'uCam'),
                uTile: gl.getUniformLocation(program, 'uTile'),
                uZoom: gl.getUniformLocation(program, 'uZoom'),
                uTex: gl.getUniformLocation(program, 'uTex'),
                uReady: gl.getUniformLocation(program, 'uReady[0]'),
                uFocusT: gl.getUniformLocation(program, 'uFocusT'),
                uFocusBoost: gl.getUniformLocation(program, 'uFocusBoost'),
                uSurfaceColor: gl.getUniformLocation(program, 'uSurfaceColor'),
                uAccentColor: gl.getUniformLocation(program, 'uAccentColor'),
            };

            vao = gl.createVertexArray();
            gl.bindVertexArray(vao);

            quadBuf = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
            gl.bufferData(
                gl.ARRAY_BUFFER,
                new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]),
                gl.STATIC_DRAW,
            );
            gl.enableVertexAttribArray(0);
            gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);

            instBuf = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, instBuf);
            gl.bufferData(gl.ARRAY_BUFFER, instData.byteLength, gl.DYNAMIC_DRAW);
            gl.enableVertexAttribArray(1);
            gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 16, 0);
            gl.vertexAttribDivisor(1, 1);

            gl.bindVertexArray(null);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
            return true;
        }

        function deleteTexArray() {
            if (gl && texArray) {
                gl.deleteTexture(texArray);
                texArray = null;
            }
        }

        function allocateTexArray(count) {
            deleteTexArray();
            if (!gl || contextLost || count <= 0) return;

            layerCount = Math.min(count, MAX_LAYERS);
            if (layerCount > 48) {
                layerW = 384;
                layerH = 576;
            } else {
                layerW = 480;
                layerH = 720;
            }
            cropCanvas.width = layerW;
            cropCanvas.height = layerH;

            texArray = gl.createTexture();
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, texArray);

            const levels = Math.floor(Math.log2(Math.max(layerW, layerH))) + 1;
            gl.texStorage3D(gl.TEXTURE_2D_ARRAY, levels, gl.RGBA8, layerW, layerH, layerCount);

            gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
            gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        }

        function flushMipmaps(force) {
            if (!gl || contextLost || !texArray || !mipmapDirty) return;
            const now = performance.now();
            if (!force && now - lastMipmapTime < MIPMAP_THROTTLE_MS) {
                if (!mipmapTimer) {
                    mipmapTimer = window.setTimeout(() => {
                        mipmapTimer = 0;
                        flushMipmaps(true);
                    }, MIPMAP_THROTTLE_MS);
                }
                return;
            }
            if (mipmapTimer) {
                clearTimeout(mipmapTimer);
                mipmapTimer = 0;
            }
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, texArray);
            gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
            mipmapDirty = false;
            lastMipmapTime = now;
            requestRender();
        }

        function drawCoverToCropCanvas(source) {
            const sw = source.width || source.naturalWidth || 1;
            const sh = source.height || source.naturalHeight || 1;
            const targetAspect = layerW / layerH;
            const srcAspect = sw / sh;

            let sx = 0;
            let sy = 0;
            let cw = sw;
            let ch = sh;
            if (srcAspect > targetAspect) {
                cw = sh * targetAspect;
                sx = (sw - cw) * 0.5;
            } else {
                ch = sw / targetAspect;
                sy = (sh - ch) * 0.22;
            }
            cropCtx.drawImage(source, sx, sy, cw, ch, 0, 0, layerW, layerH);
        }

        async function fetchImageSource(url) {
            const resp = await fetch(url, { credentials: 'same-origin' });
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const blob = await resp.blob();
            if (typeof createImageBitmap === 'function') {
                return await createImageBitmap(blob);
            }
            return await new Promise((resolve, reject) => {
                const img = new Image();
                const objUrl = URL.createObjectURL(blob);
                img.onload = () => {
                    URL.revokeObjectURL(objUrl);
                    resolve(img);
                };
                img.onerror = () => {
                    URL.revokeObjectURL(objUrl);
                    reject(new Error('Image decode failed'));
                };
                img.src = objUrl;
            });
        }

        function uploadLayerFromSource(layerIdx, source) {
            if (!gl || contextLost || !texArray || layerIdx >= layerCount) return;
            drawCoverToCropCanvas(source);
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, texArray);
            gl.texSubImage3D(
                gl.TEXTURE_2D_ARRAY,
                0,
                0,
                0,
                layerIdx,
                layerW,
                layerH,
                1,
                gl.RGBA,
                gl.UNSIGNED_BYTE,
                cropCanvas,
            );
            readyTargets[layerIdx] = 1.0;
            mipmapDirty = true;
            flushMipmaps(false);
            requestRender();
        }

        function startProgressiveLoad(activeItems, gen) {
            const total = Math.min(activeItems.length, MAX_LAYERS);
            if (total === 0) return;

            let nextIdx = 0;
            let inFlight = 0;

            function pump() {
                if (destroyed || gen !== loadGen || contextLost) return;
                while (inFlight < LOAD_CONCURRENCY && nextIdx < total) {
                    const layerIdx = nextIdx++;
                    const item = activeItems[layerIdx];
                    const primaryUrl = (item && (item.canvas_poster || item.poster)) || FALLBACK_POSTER;
                    inFlight++;

                    (async () => {
                        let source = null;
                        try {
                            source = await fetchImageSource(primaryUrl);
                        } catch (_err) {
                            if (primaryUrl !== FALLBACK_POSTER) {
                                try {
                                    source = await fetchImageSource(FALLBACK_POSTER);
                                } catch (_fallbackErr) {
                                    source = null;
                                }
                            }
                        }

                        if (destroyed || gen !== loadGen || contextLost) {
                            if (source && typeof source.close === 'function') source.close();
                            return;
                        }

                        if (source) {
                            uploadLayerFromSource(layerIdx, source);
                            if (typeof source.close === 'function') source.close();
                        } else {
                            // Keep dark surface placeholder cleanly
                            readyTargets[layerIdx] = 0.0;
                        }
                    })().finally(() => {
                        inFlight--;
                        if (gen === loadGen && !destroyed && !contextLost) {
                            if (nextIdx >= total && inFlight === 0) {
                                flushMipmaps(true);
                            } else {
                                pump();
                            }
                        }
                    });
                }
            }

            pump();
        }

        function updateMetrics() {
            const rect = stage.getBoundingClientRect();
            viewW = Math.max(1, rect.width);
            viewH = Math.max(1, rect.height);
            dpr = Math.min(window.devicePixelRatio || 1, 2);

            const targetW = Math.round(viewW * dpr);
            const targetH = Math.round(viewH * dpr);
            if (canvas.width !== targetW || canvas.height !== targetH) {
                canvas.width = targetW;
                canvas.height = targetH;
            }

            tileW = Math.round(Math.max(148, Math.min(216, viewW * 0.145)));
            tileH = Math.round(tileW * 1.5);
            const gap = Math.round(tileW * 0.13);
            strideX = tileW + gap;
            strideY = tileH + gap;
        }

        // Map screen pointer -> world field coordinates
        function toField(clientX, clientY) {
            const rect = canvas.getBoundingClientRect();
            const sx = clientX - rect.left;
            const sy = clientY - rect.top;

            const ndcX = (sx / Math.max(1, rect.width)) * 2 - 1;
            const ndcY = 1 - (sy / Math.max(1, rect.height)) * 2;

            const viewX = ndcX * (viewW * 0.5);
            const viewY = -ndcY * (viewH * 0.5);
            return {
                x: camX + viewX / zoom,
                y: camY + viewY / zoom,
            };
        }

        function hitTestCell(clientX, clientY) {
            if (!layerCount) return null;
            const world = toField(clientX, clientY);
            const gx = Math.round(world.x / strideX);
            const gy = Math.round(world.y / strideY);
            const cx = gx * strideX;
            const cy = gy * strideY;

            if (Math.abs(world.x - cx) <= tileW * 0.5 && Math.abs(world.y - cy) <= tileH * 0.5) {
                const layerIdx = pickLayerIndex(gx, gy, layerCount);
                return { gx, gy, layerIdx };
            }
            return null;
        }

        function updateHoverFromPointer() {
            if (!pointerInside || isDragging || focusTarget > 0.5 || !layerCount) {
                if (hoveredCell !== null) {
                    hoveredCell = null;
                    canvas.classList.remove('is-pointer');
                    if (lastHoveredItemIdx !== -1) {
                        lastHoveredItemIdx = -1;
                        if (onHover) onHover(null);
                    }
                    requestRender();
                }
                return;
            }

            const hit = hitTestCell(pointerX, pointerY);
            const changed =
                (hit && !hoveredCell) ||
                (!hit && hoveredCell) ||
                (hit && hoveredCell && (hit.gx !== hoveredCell.gx || hit.gy !== hoveredCell.gy));

            hoveredCell = hit;
            canvas.classList.toggle('is-pointer', Boolean(hit));

            const itemIdx = hit ? hit.layerIdx : -1;
            if (itemIdx !== lastHoveredItemIdx) {
                lastHoveredItemIdx = itemIdx;
                if (onHover) onHover(itemIdx >= 0 ? items[itemIdx] : null);
            }
            if (changed) requestRender();
        }

        function requestRender() {
            if (destroyed || !active || contextLost || document.hidden) return;
            if (!rafId) {
                lastFrameTime = performance.now();
                rafId = requestAnimationFrame(frameLoop);
            }
        }

        function stopLoop() {
            if (rafId) {
                cancelAnimationFrame(rafId);
                rafId = 0;
            }
        }

        function renderFrame(dt) {
            if (!gl || contextLost || !program || !vao) return false;

            let keepGoing = false;

            // Smooth camera physics
            if (!isDragging) {
                if (focusTarget > 0.5 && focusedCell) {
                    const targetX = focusedCell.gx * strideX;
                    const targetY = focusedCell.gy * strideY + tileH * 0.22;
                    const ease = reducedMotion ? 1 : Math.min(1, dt * 8.5);
                    camX += (targetX - camX) * ease;
                    camY += (targetY - camY) * ease;
                    velX *= 0.8;
                    velY *= 0.8;
                    if (Math.hypot(targetX - camX, targetY - camY) > 0.4) {
                        keepGoing = true;
                    }
                } else {
                    const decay = Math.pow(0.0012, dt);
                    camX -= velX * dt;
                    camY -= velY * dt;
                    velX *= decay;
                    velY *= decay;
                    if (Math.hypot(velX, velY) > 1.2) {
                        keepGoing = true;
                    } else {
                        velX = 0;
                        velY = 0;
                    }
                }
            } else {
                keepGoing = true;
            }

            // Smooth zoom-to-focus transition
            const focusEase = reducedMotion ? 1 : Math.min(1, dt * 9.5);
            focusT += (focusTarget - focusT) * focusEase;
            if (Math.abs(focusT - focusTarget) > 0.002) {
                keepGoing = true;
            } else {
                focusT = focusTarget;
                if (focusT === 0) focusedCell = null;
            }
            zoom = 1.0 + focusT * 0.22;

            // Smooth hover energy
            const hoverTarget = hoveredCell ? 1 : 0;
            hoverEnergy += (hoverTarget - hoverEnergy) * Math.min(1, dt * 12);
            if (Math.abs(hoverEnergy - hoverTarget) > 0.004) {
                keepGoing = true;
            } else {
                hoverEnergy = hoverTarget;
            }

            // Smooth per-layer texture fade-in
            const fadeStep = reducedMotion ? 1 : dt * 4.2;
            for (let i = 0; i < layerCount; i++) {
                if (readyVals[i] < readyTargets[i]) {
                    readyVals[i] = Math.min(readyTargets[i], readyVals[i] + fadeStep);
                    keepGoing = true;
                }
            }

            gl.viewport(0, 0, canvas.width, canvas.height);
            gl.clearColor(canvasRgb[0], canvasRgb[1], canvasRgb[2], 1.0);
            gl.clear(gl.COLOR_BUFFER_BIT);

            if (!layerCount || !texArray) return false;

            // Compute visible infinite grid range with +2 margin for lens bend
            const halfW = (viewW * 0.5) / zoom;
            const halfH = (viewH * 0.5) / zoom;
            const minGx = Math.floor((camX - halfW) / strideX) - 2;
            const maxGx = Math.ceil((camX + halfW) / strideX) + 2;
            const minGy = Math.floor((camY - halfH) / strideY) - 2;
            const maxGy = Math.ceil((camY + halfH) / strideY) + 2;

            const needed = (maxGx - minGx + 1) * (maxGy - minGy + 1);
            if (needed > instCapacity) {
                instCapacity = Math.max(needed, instCapacity * 2);
                instData = new Float32Array(instCapacity * 4);
                gl.bindBuffer(gl.ARRAY_BUFFER, instBuf);
                gl.bufferData(gl.ARRAY_BUFFER, instData.byteLength, gl.DYNAMIC_DRAW);
            }

            let count = 0;
            let deferredFocus = null;
            for (let gy = minGy; gy <= maxGy; gy++) {
                for (let gx = minGx; gx <= maxGx; gx++) {
                    const layerIdx = pickLayerIndex(gx, gy, layerCount);
                    const isHovered =
                        hoveredCell && hoveredCell.gx === gx && hoveredCell.gy === gy;
                    const isFocused =
                        focusedCell && focusedCell.gx === gx && focusedCell.gy === gy;

                    const flags = (isFocused ? 2.0 : 0.0) + (isHovered ? hoverEnergy : 0.0);
                    if (isFocused) {
                        deferredFocus = [gx * strideX, gy * strideY, layerIdx, flags];
                        continue;
                    }
                    const base = count * 4;
                    instData[base] = gx * strideX;
                    instData[base + 1] = gy * strideY;
                    instData[base + 2] = layerIdx;
                    instData[base + 3] = flags;
                    count++;
                }
            }
            if (deferredFocus) {
                const base = count * 4;
                instData[base] = deferredFocus[0];
                instData[base + 1] = deferredFocus[1];
                instData[base + 2] = deferredFocus[2];
                instData[base + 3] = deferredFocus[3];
                count++;
            }

            gl.useProgram(program);
            gl.bindVertexArray(vao);

            gl.bindBuffer(gl.ARRAY_BUFFER, instBuf);
            gl.bufferSubData(gl.ARRAY_BUFFER, 0, instData.subarray(0, count * 4));

            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, texArray);

            // Clamp focused poster height to <= 58% of stage height so it never clips on short viewports
            const maxFocusMult = Math.max(1.06, Math.min(1.36, (viewH * 0.58) / Math.max(1, tileH * zoom)));
            const focusBoost = maxFocusMult - 1.0;

            gl.uniform1i(uniforms.uTex, 0);
            gl.uniform2f(uniforms.uRes, viewW, viewH);
            gl.uniform2f(uniforms.uCam, camX, camY);
            gl.uniform2f(uniforms.uTile, tileW, tileH);
            gl.uniform1f(uniforms.uZoom, zoom);
            gl.uniform1fv(uniforms.uReady, readyVals);
            gl.uniform1f(uniforms.uFocusT, focusT);
            gl.uniform1f(uniforms.uFocusBoost, focusBoost);
            gl.uniform3f(uniforms.uSurfaceColor, surfaceRgb[0], surfaceRgb[1], surfaceRgb[2]);
            gl.uniform3f(uniforms.uAccentColor, accentRgb[0], accentRgb[1], accentRgb[2]);

            gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, count);
            gl.bindVertexArray(null);

            return keepGoing;
        }

        function frameLoop(now) {
            rafId = 0;
            if (destroyed || !active || contextLost || document.hidden) return;
            const dt = Math.min(0.05, Math.max(0.001, (now - lastFrameTime) / 1000));
            lastFrameTime = now;

            const keepGoing = renderFrame(dt);
            if (keepGoing) {
                rafId = requestAnimationFrame(frameLoop);
            }
        }

        // Pointer & Wheel Handlers
        function onPointerDown(e) {
            if (e.button !== 0 || !active || !layerCount) return;
            if (focusTarget > 0.5) return;
            isDragging = true;
            pointerId = e.pointerId;
            dragStartX = e.clientX;
            dragStartY = e.clientY;
            dragLastX = e.clientX;
            dragLastY = e.clientY;
            dragMoved = 0;
            velX = 0;
            velY = 0;
            canvas.classList.add('is-dragging');
            canvas.setPointerCapture(e.pointerId);
            requestRender();
        }

        function onPointerMove(e) {
            pointerInside = true;
            pointerX = e.clientX;
            pointerY = e.clientY;

            if (isDragging && e.pointerId === pointerId) {
                const dx = e.clientX - dragLastX;
                const dy = e.clientY - dragLastY;
                dragLastX = e.clientX;
                dragLastY = e.clientY;
                dragMoved += Math.hypot(dx, dy);

                camX -= dx / zoom;
                camY -= dy / zoom;
                velX = velX * 0.45 + (dx * 48) * 0.55;
                velY = velY * 0.45 + (dy * 48) * 0.55;
                requestRender();
                return;
            }
            updateHoverFromPointer();
        }

        function onPointerUp(e) {
            if (!isDragging || e.pointerId !== pointerId) return;
            isDragging = false;
            pointerId = null;
            canvas.classList.remove('is-dragging');
            try {
                canvas.releasePointerCapture(e.pointerId);
            } catch (_err) {
                // Ignore if already released
            }

            if (dragMoved < 7) {
                velX = 0;
                velY = 0;
                const hit = hitTestCell(e.clientX, e.clientY);
                if (hit && items[hit.layerIdx]) {
                    focusedCell = {
                        gx: hit.gx,
                        gy: hit.gy,
                        layerIdx: hit.layerIdx,
                        item: items[hit.layerIdx],
                    };
                    focusTarget = 1;
                    if (onHover) onHover(null);
                    if (onSelect) onSelect(items[hit.layerIdx]);
                }
            }
            requestRender();
        }

        function onPointerLeave() {
            pointerInside = false;
            if (!isDragging) updateHoverFromPointer();
        }

        function onWheel(e) {
            if (!active || !layerCount) return;
            e.preventDefault();
            if (focusTarget > 0.5) {
                if (onCloseFocus) onCloseFocus();
                return;
            }
            const dx = e.shiftKey && Math.abs(e.deltaX) < 1 ? e.deltaY : e.deltaX;
            const dy = e.shiftKey && Math.abs(e.deltaX) < 1 ? 0 : e.deltaY;
            camX += (dx * 0.9) / zoom;
            camY += (dy * 0.9) / zoom;
            velX = -dx * 9;
            velY = -dy * 9;
            requestRender();
        }

        function onVisibilityChange() {
            if (document.hidden) {
                stopLoop();
            } else if (active) {
                requestRender();
            }
        }

        function onContextLost(e) {
            e.preventDefault();
            contextLost = true;
            stopLoop();
        }

        function onContextRestored() {
            contextLost = false;
            syncThemeColors();
            if (initGLResources()) {
                updateMetrics();
                if (items.length > 0) {
                    loadGen++;
                    readyVals.fill(0);
                    readyTargets.fill(0);
                    allocateTexArray(items.length);
                    startProgressiveLoad(items, loadGen);
                }
                requestRender();
            }
        }

        const resizeObserver = new ResizeObserver(() => {
            if (!active || destroyed) return;
            updateMetrics();
            requestRender();
        });

        // Observe theme attribute changes so canvas surface/accent stays synchronized
        const themeObserver = new MutationObserver(() => {
            syncThemeColors();
            requestRender();
        });
        themeObserver.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ['data-theme'],
        });

        // Initialize WebGL2 resources
        syncThemeColors();
        if (!initGLResources()) {
            themeObserver.disconnect();
            return null;
        }

        canvas.addEventListener('pointerdown', onPointerDown);
        canvas.addEventListener('pointermove', onPointerMove);
        canvas.addEventListener('pointerup', onPointerUp);
        canvas.addEventListener('pointercancel', onPointerUp);
        canvas.addEventListener('pointerleave', onPointerLeave);
        canvas.addEventListener('wheel', onWheel, { passive: false });
        canvas.addEventListener('webglcontextlost', onContextLost);
        canvas.addEventListener('webglcontextrestored', onContextRestored);
        document.addEventListener('visibilitychange', onVisibilityChange);
        resizeObserver.observe(stage);

        return {
            setItems(nextItems) {
                const sliced = Array.isArray(nextItems) ? nextItems.slice(0, MAX_LAYERS) : [];
                const nextSig = sliced.map((it) => `${it.index}:${it.canvas_poster || ''}`).join('|');

                // Skip VRAM reallocation & camera reset when switching back to Canvas with identical items
                if (nextSig === lastItemsSig && texArray && sliced.length > 0) {
                    items = sliced;
                    if (active) {
                        updateMetrics();
                        requestRender();
                    }
                    return;
                }

                lastItemsSig = nextSig;
                items = sliced;
                loadGen++;
                readyVals.fill(0);
                readyTargets.fill(0);
                hoveredCell = null;
                lastHoveredItemIdx = -1;
                focusedCell = null;
                focusT = 0;
                focusTarget = 0;
                velX = 0;
                velY = 0;
                camX = 0;
                camY = 0;

                if (items.length === 0) {
                    layerCount = 0;
                    deleteTexArray();
                    stopLoop();
                    return;
                }

                allocateTexArray(items.length);
                startProgressiveLoad(items, loadGen);
                if (active) {
                    updateMetrics();
                    requestRender();
                }
            },

            setActive(isActive) {
                active = Boolean(isActive);
                if (active) {
                    syncThemeColors();
                    updateMetrics();
                    requestRender();
                } else {
                    stopLoop();
                }
            },

            clearFocus() {
                focusTarget = 0;
                requestRender();
            },

            destroy() {
                if (destroyed) return;
                destroyed = true;
                active = false;
                loadGen++;
                stopLoop();
                if (mipmapTimer) {
                    clearTimeout(mipmapTimer);
                    mipmapTimer = 0;
                }
                resizeObserver.disconnect();
                themeObserver.disconnect();
                canvas.removeEventListener('pointerdown', onPointerDown);
                canvas.removeEventListener('pointermove', onPointerMove);
                canvas.removeEventListener('pointerup', onPointerUp);
                canvas.removeEventListener('pointercancel', onPointerUp);
                canvas.removeEventListener('pointerleave', onPointerLeave);
                canvas.removeEventListener('wheel', onWheel);
                canvas.removeEventListener('webglcontextlost', onContextLost);
                canvas.removeEventListener('webglcontextrestored', onContextRestored);
                document.removeEventListener('visibilitychange', onVisibilityChange);

                if (gl && !contextLost) {
                    deleteTexArray();
                    if (instBuf) gl.deleteBuffer(instBuf);
                    if (quadBuf) gl.deleteBuffer(quadBuf);
                    if (vao) gl.deleteVertexArray(vao);
                    if (program) gl.deleteProgram(program);
                }
                instBuf = null;
                quadBuf = null;
                vao = null;
                program = null;
                gl = null;
            },
        };
    };
})();
