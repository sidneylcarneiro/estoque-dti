"""Ajudante para o header HTMX ``HX-Trigger`` de alertas modernos (SweetAlert2).

Gera o payload JSON que, quando enviado no header ``HX-Trigger``, dispara o
evento customizado ``mostrarAlerta`` no frontend (ver o listener global em
``base.html``). O frontend exibe um ``Swal.fire`` e, no caso de sucesso com
``limpar_form_id``, limpa o formulário indicado automaticamente.
"""
import json
from typing import Optional


def hx_trigger_mostrar_alerta(
    tipo: str,
    titulo: str,
    mensagem: str,
    limpar_form_id: Optional[str] = None,
) -> str:
    """Serializa o payload ``HX-Trigger`` para o evento ``mostrarAlerta``.

    ``tipo`` deve ser ``success`` ou ``error``. Com ``limpar_form_id`` presente
    e tipo ``success``, o frontend executa ``document.getElementById(id).reset()``.
    """
    payload = {"tipo": tipo, "titulo": titulo, "mensagem": mensagem}
    if limpar_form_id:
        payload["limparFormId"] = limpar_form_id
    # ensure_ascii=True (padrão) mantém o header ASCII puro; o JSON.parse do
    # HTMX decodifica os \uXXXX sem problemas.
    return json.dumps({"mostrarAlerta": payload})