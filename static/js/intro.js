document.addEventListener('DOMContentLoaded', () => {
    const canvas = document.getElementById('universe-canvas');
    const ctx = canvas.getContext('2d');
    const skipButton = document.getElementById('skip-intro');

    let particles = [];
    let animationFrame;
    let width;
    let height;
    let completed = false;

    function resizeCanvas() {
        width = canvas.width = window.innerWidth;
        height = canvas.height = window.innerHeight;
        createParticles();
    }

    function createParticles() {
        const count = Math.min(130, Math.floor(width * height / 10000));

        particles = Array.from({ length: count }, () => ({
            x: Math.random() * width,
            y: Math.random() * height,
            vx: (Math.random() - 0.5) * 0.35,
            vy: (Math.random() - 0.5) * 0.35,
            radius: Math.random() * 1.8 + 0.5,
            alpha: Math.random() * 0.7 + 0.2
        }));
    }

    function drawUniverse() {
        ctx.clearRect(0, 0, width, height);

        particles.forEach((particle, index) => {
            particle.x += particle.vx;
            particle.y += particle.vy;

            if (particle.x < 0 || particle.x > width) particle.vx *= -1;
            if (particle.y < 0 || particle.y > height) particle.vy *= -1;

            ctx.beginPath();
            ctx.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(180, 160, 255, ${particle.alpha})`;
            ctx.fill();

            for (let j = index + 1; j < particles.length; j++) {
                const other = particles[j];
                const dx = particle.x - other.x;
                const dy = particle.y - other.y;
                const distance = Math.sqrt(dx * dx + dy * dy);

                if (distance < 115) {
                    ctx.beginPath();
                    ctx.moveTo(particle.x, particle.y);
                    ctx.lineTo(other.x, other.y);
                    ctx.strokeStyle = `rgba(100, 180, 255, ${0.16 * (1 - distance / 115)})`;
                    ctx.lineWidth = 0.7;
                    ctx.stroke();
                }
            }
        });

        animationFrame = requestAnimationFrame(drawUniverse);
    }

    function enterFRENDER() {
        if (completed) return;

        completed = true;
        sessionStorage.setItem('frender_intro_seen', 'true');

        document.body.classList.add('intro-exit');

        setTimeout(() => {
            window.location.href = '/accounts/login/';
        }, 800);
    }

    if (sessionStorage.getItem('frender_intro_seen') === 'true') {
        window.location.replace('/accounts/login/');
        return;
    }

    resizeCanvas();
    drawUniverse();

    window.addEventListener('resize', resizeCanvas);

    skipButton.addEventListener('click', enterFRENDER);

    setTimeout(enterFRENDER, 6500);

    window.addEventListener('pagehide', () => {
        cancelAnimationFrame(animationFrame);
    });
});
