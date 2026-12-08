// Leitor de código de barras USB: ao final da leitura ele envia "Enter" (keyCode 13).
// Esse Enter não pode enviar o formulário: preventDefault evita o submit.
// O foco para o próximo campo (quantidade) só é transferido após o swap HTMX,
// quando o resumo de um único item é confirmado (presença de input hidden name="codigo_barras").
// Com hx-boost este script roda a cada navegação: a guarda evita listeners duplicados.
if (!window.estoqueLeitorCodigoBarrasIniciado) {
    window.estoqueLeitorCodigoBarrasIniciado = true;

    document.addEventListener('keydown', function (evento) {
        const campo = evento.target;
        if (!campo.matches || !campo.matches('[data-leitor-codigo-barras]')) return;
        if (evento.key !== 'Enter' && evento.keyCode !== 13) return;

        evento.preventDefault();
    });
}
