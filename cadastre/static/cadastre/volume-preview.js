'use strict';

function renderVolumePreview(container, evidence, onMove) {
    try {
        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0x0f172a);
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
        }

        evidence.sections.forEach(part => prism(part.polygons, part.bottom, part.top, 0x38bdf8, 0.16));
        evidence.conflicts.forEach(conflict => conflict.sections.forEach(
            part => prism(part.polygons, part.bottom, part.top, 0xfb7185, 0.65)
        ));
        const bounds = new THREE.Box3().setFromObject(group);
        const center = bounds.getCenter(new THREE.Vector3());
        const radius = bounds.getBoundingSphere(new THREE.Sphere()).radius;
        const camera = new THREE.PerspectiveCamera(42, 1, radius / 100, radius * 20);
        const renderer = new THREE.WebGLRenderer({antialias: true});
        container.append(renderer.domElement);
        const orbit = new THREE.OrbitControls(camera, renderer.domElement);
        orbit.target.copy(center);
        camera.position.copy(center).addScaledVector(new THREE.Vector3(1, 0.85, 1.25), radius * 3);
        orbit.update();
        const render = () => renderer.render(scene, camera);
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
            const handles = points.map(([east, north]) => {
                const mesh = new THREE.Mesh(
                    new THREE.SphereGeometry(Math.max(.06, radius * .018), 10, 8),
                    new THREE.MeshBasicMaterial({color: 0xfde68a, depthTest: false}),
                );
                mesh.position.set(east, height, -north);
                mesh.renderOrder = 5;
                group.add(mesh);
                return mesh;
            });
            const canvas = renderer.domElement;
            let active;
            function aim(event) {
                const rect = canvas.getBoundingClientRect();
                ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1,
                    1 - (event.clientY - rect.top) / rect.height * 2), camera);
            }
            canvas.addEventListener('pointerdown', event => {
                if (event.button !== 0) return;
                aim(event);
                const hit = ray.intersectObjects(handles)[0];
                if (!hit) return;
                event.stopImmediatePropagation();
                active = {mesh: hit.object, original: hit.object.position.clone(), id: event.pointerId,
                    startX: event.clientX, startY: event.clientY};
                orbit.enabled = false;
                canvas.setPointerCapture(event.pointerId);
            }, true);
            canvas.addEventListener('pointermove', event => {
                if (active?.id !== event.pointerId) return;
                aim(event);
                const point = ray.ray.intersectPlane(plane, new THREE.Vector3());
                if (point) { active.mesh.position.copy(point); render(); }
            });
            canvas.addEventListener('pointerup', event => {
                if (active?.id !== event.pointerId) return;
                const {mesh, original, startX, startY} = active;
                active = null;
                orbit.enabled = true;
                aim(event);
                const moved = ray.ray.intersectPlane(plane, new THREE.Vector3());
                mesh.position.copy(original);
                render();
                if (moved && Math.hypot(event.clientX - startX, event.clientY - startY) >= 2) {
                    onMove(handles.indexOf(mesh), moved.x, -moved.z);
                }
            });
            canvas.addEventListener('lostpointercapture', () => {
                if (active) {
                    active.mesh.position.copy(active.original);
                    active = null;
                    orbit.enabled = true;
                    render();
                }
            });
        }
        const observer = new ResizeObserver(resize);
        observer.observe(container);
        orbit.addEventListener('change', render);
        resize();
        return () => {
            observer.disconnect();
            orbit.dispose();
            group.traverse(object => {
                object.geometry?.dispose();
                object.material?.dispose();
            });
            renderer.dispose();
            renderer.domElement.remove();
        };
    } catch {
        container.textContent = '3D preview unavailable. Spatial measurements are listed alongside it.';
    }
}
