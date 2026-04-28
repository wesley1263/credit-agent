"""Gera 3 PDFs fictícios de contratos/processos em data/sample_docs/."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUTPUT_DIR = Path(__file__).parent.parent / "data" / "sample_docs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DOCUMENTS = [
    (
        "contrato_cessao_001.pdf",
        [
            "CONTRATO DE CESSÃO DE CRÉDITO Nº 001/2024",
            "Art. 1 - O CEDENTE cede ao CESSIONÁRIO crédito no valor de R$ 250.000,00.",
            "Art. 2 - O débito encontra-se vencido há 180 dias, contados de 15/01/2024.",
            "Art. 3 - Juros de mora: 2% ao mês. Multa contratual: 10% sobre o saldo devedor.",
            "Art. 4 - Garantia: imóvel localizado na Rua das Flores, 100, avaliado em R$ 800.000,00.",
            "Art. 5 - Em caso de inadimplência superior a 30 dias, o credor poderá executar a garantia.",
            "Cláusula 6 - O devedor reconhece expressamente a dívida e abre mão de qualquer contestação.",
        ],
    ),
    (
        "processo_execucao_002.pdf",
        [
            "AÇÃO DE EXECUÇÃO DE TÍTULO EXTRAJUDICIAL Nº 0012345-67.2023.8.26.0100",
            "Valor da execução: R$ 180.000,00 (cento e oitenta mil reais)",
            "Situação: Penhora de conta bancária deferida pelo juízo em 10/03/2024.",
            "Prazo para oposição de embargos à execução: 15 dias úteis a partir da intimação.",
            "O executado possui outros dois processos de execução em andamento no mesmo foro.",
            "Bens localizados: veículo Volkswagen Gol 2019, avaliado em R$ 35.000,00.",
            "Histórico: devedor não apresentou defesa em nenhuma das fases processuais.",
        ],
    ),
    (
        "relatorio_credito_003.pdf",
        [
            "RELATÓRIO DE ANÁLISE DE CRÉDITO ESTRESSADO — CONFIDENCIAL",
            "Devedor: Empresa XYZ Ltda — CNPJ 12.345.678/0001-90",
            "Score de crédito: 280/1000 (classificação: alto risco)",
            "Dívida total consolidada: R$ 430.000,00",
            "Tempo médio de inadimplência: 210 dias",
            "Protestos em cartório: 3 protestos ativos",
            "Ações judiciais: 4 execuções em andamento, 1 ação de busca e apreensão",
            "Patrimônio identificado: imóvel (R$ 800k) + veículo (R$ 35k) = R$ 835.000,00",
            "Índice de recuperabilidade estimado: 65% considerando garantias disponíveis",
            "Recomendação preliminar: acionar garantia imobiliária prioritariamente.",
        ],
    ),
]


def generate_pdf(filename: str, lines: list[str]) -> None:
    path = OUTPUT_DIR / filename
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 60
    for line in lines:
        c.drawString(40, y, line)
        y -= 20
    c.save()
    print(f"Gerado: {path}")


if __name__ == "__main__":
    for filename, lines in DOCUMENTS:
        generate_pdf(filename, lines)
    print(f"\n{len(DOCUMENTS)} documentos gerados em {OUTPUT_DIR}")
