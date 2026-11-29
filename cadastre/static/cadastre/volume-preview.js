'use strict';

function renderVolumePreview(container, evidence, onMove, {frameSections, cameraLink, background = 0x0f172a, primary = 0x38bdf8, scrollZoom = true, distance = 3, grid = false, motionButton} = {}) {
    try {
        const scene = new THREE.Scene();
        scene.background = new THREE.Color(background);
        const group = new THREE.Group();
        scene.add(group);

        function prism(polygons, bottom, top, color, opacity) {
            const shapes = polygons.map(([outline, ...holes]) => {
                const vectors = ring => ring.slice(0, -1).map(([x, y]) => new THREE.Vector2(x, y));
                const shape = new THREE.Shape(vectors(outline));
                shape.holes = holes.map(ring => new THREE.Path(vectors(ring)));
                return shape;
            });
            const geometry = new THREE.ExtrudeGeometry(shapes, {depth: top - bottom, bevelEnabled: false});
            geometry.rotateX(-Math.PI / 2);
            const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({color, transparent: true, opacity, depthWrite: false}));
            mesh.position.y = bottom - evidence.bottom;
            mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry), new THREE.LineBasicMaterial({color})));
            group.add(mesh);
            return mesh;
        }

        const floors = evidence.sections.map(part => {
            const mesh = prism(part.polygons, part.bottom, part.top, part.color ?? primary, part.opacity ?? 0.16);
            return {mesh, height: mesh.position.y};
        });
        evidence.conflicts.forEach(conflict => conflict.sections.forEach(
            part => prism(part.polygons, part.bottom, part.top, 0xfb7185, 0.65)
        ));
        (evidence.comparison_sections || []).forEach(
            part => prism(part.polygons, part.bottom, part.top, 0xfbbf24, 0.16)
        );
        const bounds = new THREE.Box3().setFromObject(group);
        if (frameSections) {
            const point = new THREE.Vector3();
            for (const part of frameSections) {
                for (const [outline] of part.polygons) {
                    for (const [east, north] of outline) {
                        bounds.expandByPoint(point.set(east, part.bottom - evidence.bottom, -north));
                        bounds.expandByPoint(point.set(east, part.top - evidence.bottom, -north));
                    }
                }
            }
        }
        const center = bounds.getCenter(new THREE.Vector3());
        const radius = bounds.getBoundingSphere(new THREE.Sphere()).radius;
        if (grid) {
            const helper = new THREE.GridHelper(radius * 4, 32, 0x436e61, 0x2b4b42);
            group.add(helper);
        }
        const camera = new THREE.PerspectiveCamera(42, 1, radius / 100, radius * 20);
        const renderer = new THREE.WebGLRenderer({antialias: true});
        container.append(renderer.domElement);
        const orbit = new THREE.OrbitControls(camera, renderer.domElement);
        orbit.enableZoom = scrollZoom;
        orbit.target.copy(center);
        camera.position.copy(center).addScaledVector(new THREE.Vector3(1, 0.85, 1.25), radius * distance);
        orbit.update();
        let placeHandles = () => {};
        const render = () => {
            renderer.render(scene, camera);
            placeHandles();
        };
        const resize = () => {
            const width = Math.max(container.clientWidth, 1);
            const height = Math.max(container.clientHeight, 1);
            camera.aspect = width / height;
            camera.updateProjectionMatrix();
            renderer.setSize(width, height);
            render();
        };
        if (onMove && evidence.vertex_editor) {
            const {points, height} = evidence.vertex_editor;
            const ray = new THREE.Raycaster();
            const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -height);
            const canvas = renderer.domElement;
            const handles = points.map(([east, north], index) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'volume-vertex';
                button.setAttribute('aria-label', `Edit vertex ${index + 1} (arrow keys or Delete)`);
                container.append(button);
                return {button, position: new THREE.Vector3(east, height, -north)};
            });
            const edges = handles.map(({position}, index) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'volume-vertex volume-edge';
                button.setAttribute('aria-label', `Insert vertex on edge ${index + 1}`);
                button.addEventListener('click', () => onMove(index, null, null, 'insert'));
                container.append(button);
                return {button, position: position.clone().lerp(handles[(index + 1) % handles.length].position, 0.5)};
            });
            placeHandles = () => {
                for (const {button, position} of [...handles, ...edges]) {
                    const point = position.clone().project(camera);
                    button.hidden = point.z < -1 || point.z > 1 || Math.abs(point.x) > 1 || Math.abs(point.y) > 1;
                    button.style.left = `${50 + point.x * 50}%`;
                    button.style.top = `${50 - point.y * 50}%`;
                }
            };
            let active;
            function aim(event) {
                const rect = canvas.getBoundingClientRect();
                ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1,
                    1 - (event.clientY - rect.top) / rect.height * 2), camera);
                return ray.ray.intersectPlane(plane, new THREE.Vector3());
            }
            handles.forEach((handle, index) => {
                const {button, position} = handle;
                button.addEventListener('keydown', event => {
                    const direction = {ArrowLeft: [-1, 0], ArrowRight: [1, 0],
                        ArrowUp: [0, 1], ArrowDown: [0, -1]}[event.key];
                    if (event.key === 'Delete') {
                        event.preventDefault();
                        onMove(index, null, null, 'delete');
                        return;
                    }
                    if (!direction) return;
                    event.preventDefault();
                    const step = event.shiftKey ? 1 : 0.1;
                    onMove(index, position.x + direction[0] * step, -position.z + direction[1] * step);
                });
                button.addEventListener('pointerdown', event => {
                    if (event.button !== 0 || active) return;
                    const start = aim(event);
                    if (!start) return;
                    active = {handle, index, start, original: position.clone(), id: event.pointerId,
                        startX: event.clientX, startY: event.clientY};
                    orbit.enabled = false;
                    button.setPointerCapture(event.pointerId);
                });
            });
            function finishDrag() {
                const gesture = active;
                active = null;
                orbit.enabled = true;
                gesture.handle.position.copy(gesture.original);
                render();
                return gesture;
            }

            for (const {button, position} of handles) {
                button.addEventListener('pointermove', event => {
                    if (active?.id !== event.pointerId) return;
                    const point = aim(event);
                    if (point) {
                        position.copy(active.original).add(point.sub(active.start));
                        render();
                    }
                });
                button.addEventListener('pointerup', event => {
                    if (active?.id !== event.pointerId) return;
                    const {index, original, start, startX, startY} = finishDrag();
                    const point = aim(event);
                    if (point && Math.hypot(event.clientX - startX, event.clientY - startY) >= 2) {
                        const moved = original.add(point.sub(start));
                        onMove(index, moved.x, -moved.z);
                    }
                });
                button.addEventListener('lostpointercapture', () => {
                    if (active?.handle.button === button) finishDrag();
                });
            }
        }
        const observer = new ResizeObserver(resize);
        observer.observe(container);
        function receiveCamera(position, target) {
            camera.position.copy(position);
            orbit.target.copy(target);
            camera.lookAt(target);
            render();
        }
        cameraLink?.add(receiveCamera);
        orbit.addEventListener('change', () => {
            render();
            if (!cameraLink) return;
            for (const receive of cameraLink) {
                if (receive !== receiveCamera) receive(camera.position, orbit.target);
            }
        });
        resize();
        let animationFrame = 0;
        let time = 0;
        let previous;
        let visible = false;
        let visibilityObserver;
        const preference = matchMedia('(prefers-reduced-motion: reduce)');
        let playing = !preference.matches;

        function animate(now) {
            time += previous === undefined ? 0 : Math.min(now - previous, 50) / 1000;
            previous = now;
            group.rotation.y = Math.sin(time * .42) * .40;
            const spread = (1 - Math.cos(time * .9)) / 2;
            floors.forEach(({mesh, height}, index) => {
                mesh.position.y = height + index * spread * .62;
            });
            render();
            animationFrame = requestAnimationFrame(animate);
        }

        function syncMotion() {
            cancelAnimationFrame(animationFrame);
            previous = undefined;
            motionButton.textContent = playing ? 'Pause animation' : 'Play animation';
            if (playing && visible && !document.hidden) animationFrame = requestAnimationFrame(animate);
        }

        function toggleMotion() {
            playing = !playing;
            syncMotion();
        }

        function applyPreference() {
            playing = !preference.matches;
            syncMotion();
        }

        if (motionButton) {
            visibilityObserver = new IntersectionObserver(([entry]) => {
                visible = entry.isIntersecting;
                syncMotion();
            });
            visibilityObserver.observe(container);
            motionButton.addEventListener('click', toggleMotion);
            preference.addEventListener('change', applyPreference);
            document.addEventListener('visibilitychange', syncMotion);
            syncMotion();
            motionButton.hidden = false;
        }
        return () => {
            if (motionButton) {
                cancelAnimationFrame(animationFrame);
                visibilityObserver.disconnect();
                motionButton.removeEventListener('click', toggleMotion);
                preference.removeEventListener('change', applyPreference);
                document.removeEventListener('visibilitychange', syncMotion);
                motionButton.hidden = true;
            }
            cameraLink?.delete(receiveCamera);
            observer.disconnect();
            orbit.dispose();
            group.traverse(object => {
                object.geometry?.dispose();
                object.material?.dispose();
            });
            renderer.dispose();
            container.replaceChildren();
        };
    } catch {
        container.textContent = '3D preview unavailable. Spatial measurements are listed alongside it.';
    }
}
