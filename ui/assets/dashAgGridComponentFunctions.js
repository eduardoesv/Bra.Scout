var dagcomponentfuncs = (window.dashAgGridComponentFunctions = window.dashAgGridComponentFunctions || {});

/**
 * Renderiza o texto da célula + botão compacto '↗' ao lado (para Jogador, Clube ou Liga).
 * Ao clicar no '↗', envia os dados para Dash via cellRendererData.
 */
dagcomponentfuncs.LinkCellRenderer = function (props) {
    const label = props.value == null ? "—" : String(props.value);
    const field = props.colDef && props.colDef.field;
    const fieldKindMap = { nome: "player", clube: "club", liga_nome: "league" };
    const kind =
        props.kind ||
        (props.cellRendererParams && props.cellRendererParams.kind) ||
        fieldKindMap[field] ||
        "player";

    const tooltipMap = {
        player: "Abrir Perfil do Jogador",
        club: "Abrir página do Clube",
        league: "Abrir página da Liga",
    };

    function onClick(e) {
        e.stopPropagation();
        if (props.setData && props.data) {
            props.setData({
                kind: kind,
                pid: props.data.player_id,
                pos: props.data.posicao,
                club: props.data.clube,
                liga_id: props.data.liga_id,
                ts: Date.now(),
            });
        }
    }

    return React.createElement(
        "div",
        {
            style: {
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "6px",
                width: "100%",
            },
        },
        React.createElement(
            "span",
            {
                style: {
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                    fontWeight: kind === "player" ? "700" : "500",
                },
            },
            label
        ),
        React.createElement(
            "button",
            {
                onClick: onClick,
                className: "ext-link-btn",
                title: tooltipMap[kind] || "Abrir página",
                style: { flexShrink: 0, marginLeft: 0 },
            },
            "↗"
        )
    );
};
