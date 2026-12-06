
from fastapi.testclient import TestClient

from main import app, validar_chave_acesso


client = TestClient(app)

CHAVE_VALIDA = "35190547960950089785550250006939831051231858"

TEXTO_PDF = (
    "RECEBEMOS DE MAGAZINE LUIZA S/A\n"
    "N°693983\n"
    "SÉRIE 25\n"
    "CHAVE DE ACESSO\n"
    "3519 0547 9609 5008 9785 5502 5000 6939 8310 5123 1858\n"
    "VALOR DO FRETE VALOR DO SEGURO DESCONTO "
    "OUTRAS DESPESAS ACESSÓRIAS VALOR DO IPI "
    "VALOR TOTAL DA NOTA\n"
    "0,00 0,00 0,00 0,00 0,00 3.254,07"
)


def documento_base():
    return {
        "fornecedor": "MAGAZINE LUIZA S/A",
        "cnpj": "47.960.950/0897-85",
        "data_emissao": "2019-05-21",
        "valor_total": 3254.07,
        "texto_original": TEXTO_PDF,
        "numero_nota": "693983",
        "chave_acesso": CHAVE_VALIDA,
    }


def test_chave_fiscal_valida():
    assert validar_chave_acesso(CHAVE_VALIDA) is True


def test_chave_fiscal_invalida():
    chave_invalida = CHAVE_VALIDA[:-1] + "9"
    assert validar_chave_acesso(chave_invalida) is False


def test_documento_consistente_aprovado():
    resposta = client.post("/validar", json=documento_base())

    assert resposta.status_code == 200

    resultado = resposta.json()

    assert resultado["valido"] is True
    assert resultado["erros"] == []
    assert resultado["chave_fiscal_validada"] == CHAVE_VALIDA
    assert resultado["identificadores_pdf"]["numero_nota"] == "693983"
    assert resultado["conferencia_financeira"]["tipo_divergencia"] is None


def test_conflito_numero_nota():
    documento = documento_base()
    documento["numero_nota"] = "999999"

    resposta = client.post("/validar", json=documento)
    resultado = resposta.json()

    assert resultado["valido"] is False
    assert any("número da nota" in erro for erro in resultado["erros"])


def test_conflito_cnpj():
    documento = documento_base()
    documento["cnpj"] = "00.000.000/0001-91"

    resposta = client.post("/validar", json=documento)
    resultado = resposta.json()

    assert resultado["valido"] is False
    assert any("CNPJ do fornecedor" in erro for erro in resultado["erros"])


def test_conflito_financeiro():
    documento = documento_base()
    documento["valor_total"] = 3300.00

    resposta = client.post("/validar", json=documento)
    resultado = resposta.json()

    assert resultado["valido"] is False
    assert resultado["conferencia_financeira"]["tipo_divergencia"] == "Valor divergente"

def test_chave_invalida_nao_e_validada():
    documento = documento_base()
    documento["chave_acesso"] = CHAVE_VALIDA[:-1] + "9"

    resultado = client.post("/validar", json=documento).json()

    assert resultado["valido"] is False
    assert resultado["chave_fiscal_validada"] == CHAVE_VALIDA
    assert any("chave de acesso" in erro for erro in resultado["erros"])


def test_ia_sem_identificadores():
    documento = documento_base()
    documento["numero_nota"] = None
    documento["chave_acesso"] = None

    resultado = client.post("/validar", json=documento).json()

    assert resultado["valido"] is True
    assert resultado["identificadores_pdf"]["numero_nota"] == "693983"
    assert resultado["chave_fiscal_validada"] == CHAVE_VALIDA


def test_numero_pdf_divergente_da_chave():
    documento = documento_base()
    documento["numero_nota"] = "693984"
    documento["texto_original"] = TEXTO_PDF.replace(
        "N°693983", "N°693984"
    )

    resultado = client.post("/validar", json=documento).json()

    assert resultado["valido"] is False
    assert any(
        "número da nota no PDF" in erro
        for erro in resultado["erros"]
    )
