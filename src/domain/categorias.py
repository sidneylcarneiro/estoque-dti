"""Catálogo padronizado de categorias da Linguagem Ubíqua do estoque.

"Ativos" designa equipamentos de TI com patrimônio e são controlados no estoque
normal sob a categoria "Ativos" (ex.: notebooks, servidores, monitores).

Esta é a fonte única usada tanto pelo <select> da tela Dar Entrada quanto pelas
validações de cadastro, garantindo que ninguém cadastre categorias fora do padrão.
"""

CATEGORIAS_PADRONIZADAS = (
    "Ativos",
    "Limpeza",
    "Periféricos",
    "Cabos",
    "Conectores",
    "Adaptadores",
    "Ferramentas",
)
