(function () {
    let draggedPid = null;

    function triggerDashInput(inputId, valueStr) {
        const el = document.getElementById(inputId);
        if (!el) return;
        const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        nativeSetter.call(el, valueStr);
        el.dispatchEvent(new Event("input", { bubbles: true }));
    }

    document.addEventListener("dragstart", function (e) {
        const row = e.target && e.target.closest ? e.target.closest(".planner-player-row[data-pid]") : null;
        if (!row) return;
        draggedPid = row.getAttribute("data-pid");
        row.style.opacity = "0.55";
        if (e.dataTransfer) {
            e.dataTransfer.effectAllowed = "move";
            e.dataTransfer.setData("text/plain", draggedPid || "");
        }
    });

    document.addEventListener("dragend", function (e) {
        const row = e.target && e.target.closest ? e.target.closest(".planner-player-row[data-pid]") : null;
        if (row) row.style.opacity = "1";
        document.querySelectorAll(".planner-pos-section.drag-over").forEach((s) => s.classList.remove("drag-over"));
        draggedPid = null;
    });

    document.addEventListener("dragover", function (e) {
        const sec = e.target && e.target.closest ? e.target.closest(".planner-pos-section[data-drop-pos]") : null;
        if (!sec || !draggedPid) return;
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
        sec.classList.add("drag-over");
    });

    document.addEventListener("dragleave", function (e) {
        const sec = e.target && e.target.closest ? e.target.closest(".planner-pos-section[data-drop-pos]") : null;
        if (sec && !sec.contains(e.relatedTarget)) {
            sec.classList.remove("drag-over");
        }
    });

    document.addEventListener("drop", function (e) {
        const sec = e.target && e.target.closest ? e.target.closest(".planner-pos-section[data-drop-pos]") : null;
        if (!sec) return;
        e.preventDefault();
        sec.classList.remove("drag-over");
        const targetPos = sec.getAttribute("data-drop-pos");
        const pid = draggedPid || (e.dataTransfer ? e.dataTransfer.getData("text/plain") : "");
        if (pid && targetPos) {
            triggerDashInput("planner-dnd-bridge", JSON.stringify({ pid: pid, pos: targetPos, ts: Date.now() }));
        }
        draggedPid = null;
    });
})();
