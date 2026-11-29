(() => {
    const assets = document.currentScript.dataset;
    const mount = document.getElementById('hero-scene');
    const glyphs = document.getElementById('earth-glyphs');
    const button = document.getElementById('hero-orbit');
    const status = document.getElementById('hero-status');
    const preference = matchMedia('(prefers-reduced-motion: reduce)');

    const loadScript = url => new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = url;
        script.onload = resolve;
        script.onerror = reject;
        document.head.append(script);
    });

    async function showEarth() {
        if (!window.THREE) await loadScript(assets.three);
        const texture = await new THREE.TextureLoader().loadAsync(assets.texture);
        let renderer;
        try {
            renderer = new THREE.WebGLRenderer({alpha: true, antialias: true});
        } catch (error) {
            texture.dispose();
            throw error;
        }

        renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(32, 1, .1, 50);
        scene.add(new THREE.HemisphereLight(0xe8fff4, 0x21344a, 1.15));
        const sun = new THREE.DirectionalLight(0xeaffed, 1.45);
        sun.position.set(-3, 4, 5);
        scene.add(sun);

        const globe = new THREE.Group();
        globe.rotation.z = .18;
        scene.add(globe);
        const earth = new THREE.Mesh(
            new THREE.SphereGeometry(1, 80, 48),
            new THREE.MeshStandardMaterial({map: texture, roughness: .94}),
        );
        earth.rotation.y = -2.9;
        globe.add(earth);

        const atmosphere = new THREE.Mesh(
            new THREE.SphereGeometry(1.035, 64, 40),
            new THREE.ShaderMaterial({
                transparent: true,
                side: THREE.BackSide,
                depthWrite: false,
                vertexShader: `
                    varying vec3 viewNormal;
                    varying vec3 viewDirection;
                    void main() {
                        vec4 positionInView = modelViewMatrix * vec4(position, 1.0);
                        viewNormal = normalize(normalMatrix * normal);
                        viewDirection = normalize(-positionInView.xyz);
                        gl_Position = projectionMatrix * positionInView;
                    }
                `,
                fragmentShader: `
                    varying vec3 viewNormal;
                    varying vec3 viewDirection;
                    void main() {
                        float rim = pow(1.0 - abs(dot(normalize(viewNormal), normalize(viewDirection))), 2.5);
                        gl_FragColor = vec4(.37, .84, .78, rim * .72);
                    }
                `,
            }),
        );
        globe.add(atmosphere);
        mount.replaceChildren(renderer.domElement);

        const render = () => renderer.render(scene, camera);
        const resize = () => {
            const width = mount.clientWidth;
            const height = mount.clientHeight;
            if (!width || !height) return;
            camera.aspect = width / height;
            camera.position.z = 4.35 / Math.min(camera.aspect, 1);
            camera.updateProjectionMatrix();
            renderer.setSize(width, height);
            render();
        };
        new ResizeObserver(resize).observe(mount);
        resize();

        let visible = false;
        let playing = !preference.matches;
        let frame;
        let previous;

        function animate(now) {
            if (previous !== undefined) earth.rotation.y += Math.min(now - previous, 50) * .00022;
            previous = now;
            render();
            frame = requestAnimationFrame(animate);
        }

        function sync() {
            cancelAnimationFrame(frame);
            previous = undefined;
            glyphs.dataset.paused = String(!playing);
            button.textContent = playing ? 'Pause rotation' : 'Play rotation';
            if (playing && visible && !document.hidden) frame = requestAnimationFrame(animate);
        }

        const observer = new IntersectionObserver(([entry]) => {
            visible = entry.isIntersecting;
            sync();
        });
        observer.observe(mount);
        document.addEventListener('visibilitychange', sync);
        preference.addEventListener('change', event => {
            playing = !event.matches;
            sync();
        });
        button.addEventListener('click', () => {
            playing = !playing;
            sync();
        });
        sync();
        button.hidden = false;
    }

    showEarth().catch(() => {
        glyphs.dataset.paused = 'true';
        status.textContent = 'Static Earth preview';
        status.hidden = false;
    });
})();
