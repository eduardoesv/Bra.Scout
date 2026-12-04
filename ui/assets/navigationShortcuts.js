(function () {
    let lastNavTs = 0;

    function clickNavBtn(id) {
        const now = Date.now();
        if (now - lastNavTs < 180) {
            return false;
        }
        const btn = document.getElementById(id);
        if (btn && !btn.disabled) {
            lastNavTs = now;
            btn.click();
            return true;
        }
        return false;
    }

    // Atalhos de teclado: Alt + Seta Esquerda (Voltar) e Alt + Seta Direita (Avançar)
    window.addEventListener("keydown", function (e) {
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : "";
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
            return;
        }
        if (e.altKey && e.key === "ArrowLeft") {
            if (clickNavBtn("btn-nav-back")) {
                e.preventDefault();
            }
        } else if (e.altKey && e.key === "ArrowRight") {
            if (clickNavBtn("btn-nav-forward")) {
                e.preventDefault();
            }
        }
    });

    // Botões laterais do mouse (button 3 = Voltar, button 4 = Avançar) — apenas mouseup com debounce
    window.addEventListener("mouseup", function (e) {
        if (e.button === 3) {
            e.preventDefault();
            e.stopPropagation();
            clickNavBtn("btn-nav-back");
        } else if (e.button === 4) {
            e.preventDefault();
            e.stopPropagation();
            clickNavBtn("btn-nav-forward");
        }
    }, true);
})();
