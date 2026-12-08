"""Popula o banco com os itens iniciais de TI, usando a API local de Gestão de Insumos.

Para cada item: cadastra em POST /insumos e, se o cadastro for criado (201),
registra a carga inicial em POST /insumos/entrada.
Se o código de barras já existir (409), a entrada é ignorada para não duplicar o saldo
em execuções repetidas do script.
"""
import sys

import httpx

BASE_URL = "http://localhost:8000"

ITENS_INICIAIS = [
    {
        "codigo_barras": "FITA-ISO-3M",
        "nome": "Fita Isolante 3M Preta",
        "categoria": "Fitas",
        "estoque_minimo": 10,
        "carga_inicial": 30,
    },
    {
        "codigo_barras": "RJ45-CAT6",
        "nome": "Conector RJ45 Cat6",
        "categoria": "Conectores",
        "estoque_minimo": 100,
        "carga_inicial": 500,
    },
    {
        "codigo_barras": "CABO-CAT6-AZUL",
        "nome": "Cabo de Rede Cat6 Azul 305m",
        "categoria": "Cabos",
        "estoque_minimo": 1,
        "carga_inicial": 3,
    },
    {
        "codigo_barras": "ALCOOL-ISO-1L",
        "nome": "Álcool Isopropílico 1L",
        "categoria": "Limpeza",
        "estoque_minimo": 2,
        "carga_inicial": 5,
    },
]


def popular_banco(cliente: httpx.Client) -> None:
    for item in ITENS_INICIAIS:
        dados_cadastro = {
            "codigo_barras": item["codigo_barras"],
            "nome": item["nome"],
            "categoria": item["categoria"],
            "estoque_minimo": item["estoque_minimo"],
        }
        cadastro = cliente.post("/insumos", json=dados_cadastro)
        print(f"POST /insumos            {item['codigo_barras']:<16} -> {cadastro.status_code}")

        if cadastro.status_code == 409:
            print("  código de barras já cadastrado; entrada ignorada para não duplicar o saldo.")
            continue
        cadastro.raise_for_status()

        entrada = cliente.post(
            "/insumos/entrada",
            json={"codigo_barras": item["codigo_barras"], "quantidade": item["carga_inicial"]},
        )
        print(
            f"POST /insumos/entrada    {item['codigo_barras']:<16} -> {entrada.status_code}"
            f" (quantidade {item['carga_inicial']})"
        )
        entrada.raise_for_status()


def main() -> int:
    try:
        with httpx.Client(base_url=BASE_URL, timeout=10.0) as cliente:
            popular_banco(cliente)
    except httpx.HTTPStatusError as erro:
        print(f"Falha na API: {erro.response.status_code} {erro.response.text}")
        return 1
    except httpx.HTTPError as erro:
        print(f"Não foi possível conectar à API em {BASE_URL}: {erro}")
        return 1

    print("Carga inicial concluída.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
