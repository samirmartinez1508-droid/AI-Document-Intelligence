
import pdfplumber
import re
import hashlib
from datetime import date
from io import BytesIO
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

app = FastAPI()
@app.get("/status")
def verificar_status():
    return {"status": "online"}

@app.post("/upload")
async def receber_documento(arquivo: UploadFile = File(...)):
    limite_bytes = 10 * 1024 * 1024
    if not arquivo.filename or not arquivo.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Formato não suportado. Envie um arquivo PDF."
        )

    conteudo = bytearray() 
    while True:
     bloco = await arquivo.read(1024 * 1024)
     if not bloco:
        break
     if len(conteudo) + len(bloco) > limite_bytes:
        raise HTTPException(
        status_code=413,
        detail="Arquivo excede o limite de 10 MiB."
    )
     conteudo.extend(bloco)

    if len(conteudo) == 0:
        raise HTTPException(
        status_code=400,
        detail="O arquivo enviado está vazio."
    )

    
    try:
        with pdfplumber.open(BytesIO(conteudo)) as leitor:
            texto_completo = ""

            for pagina in leitor.pages:
                texto_completo += pagina.extract_text(layout=True) or ""
                texto_completo += "\n"

            total_paginas = len(leitor.pages)

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="O conteúdo enviado não é um PDF válido ou não pôde ser lido."
        )

    
    if not texto_completo.strip():
        raise HTTPException(
            status_code=422,
            detail={
                "motivo": "PDF sem texto extraível. Necessário OCR ou revisão manual.",
                "documento_id": hashlib.sha256(conteudo).hexdigest()
            }
        )

    return {
        "arquivo_recebido": arquivo.filename,
        "tamanho_bytes": len(conteudo),
        "paginas": total_paginas,
        "texto": texto_completo,
        "documento_id": hashlib.sha256(conteudo).hexdigest()
    }


def extrair_valor_servicos(texto: str) -> Optional[float]:
    linhas = texto.splitlines()

    def converter_valor(valor: str) -> float:
        return float(valor.replace(".", "").replace(",", "."))

    padrao_monetario = r"\d[\d.]*,\d{2}"

    for indice, linha in enumerate(linhas):
        linha_limpa = linha.strip()

        # Caso 1: DANFE com valores distribuídos em colunas
        if (
            "VALOR TOTAL DA NOTA" in linha_limpa.upper()
            and "VALOR DO FRETE" in linha_limpa.upper()
        ):
            if indice + 1 < len(linhas):
                proxima_linha = linhas[indice + 1]
                valores = re.findall(padrao_monetario, proxima_linha)

                if len(valores) >= 2:
                    return converter_valor(valores[-1])

        # Caso 2: valor identificado na mesma linha do rótulo
       
        padroes = [
            r"Valor Total da Nota(?: Fiscal)?[ \t]*(?:R\$[ \t]*)?([\d.]+,\d{2})",
            r"Valor dos Servi[çc]os[ \t]+(?:R\$[ \t]*)?([\d.]+,\d{2})"
        ]

        for padrao in padroes:
            resultado = re.search(
                padrao,
                linha_limpa,
                flags=re.IGNORECASE
            )

            if resultado:
                return converter_valor(resultado.group(1))

    return None

def validar_chave_acesso(chave: Optional[str]) -> bool:
    if not chave:
        return False

    chave_limpa = re.sub(r"\s", "", chave)

    if not chave_limpa.isascii() or not chave_limpa.isdigit():
        return False

    if len(chave_limpa) != 44:
        return False

    soma = 0
    peso = 2

    for digito in reversed(chave_limpa[:43]):
        soma += int(digito) * peso
        peso = 2 if peso == 9 else peso + 1

    resto = soma % 11
    digito_verificador = 11 - resto

    if digito_verificador >= 10:
        digito_verificador = 0

    return digito_verificador == int(chave_limpa[-1])

    return digito_verificador == int(chave_limpa[-1])

def extrair_identificadores_fiscais(texto: str) -> dict:
    numero_nota = None
    chave_acesso = None

    # Identifica o número da NF-e.
    resultado_numero = re.search(
        r"\bN[º°]\s*(\d{1,9})\b",
        texto,
        flags=re.IGNORECASE
    )

    if resultado_numero:
        numero_nota = resultado_numero.group(1)

    # Localiza uma chave de acesso próxima ao rótulo fiscal.
    resultado_rotulo = re.search(
        r"CHAVE\s+DE\s+ACESSO",
        texto,
        flags=re.IGNORECASE
    )

    if resultado_rotulo:
        trecho = texto[
            resultado_rotulo.end():resultado_rotulo.end() + 300
        ]

        candidatos = re.findall(
            r"(?<!\d)(?:\d{4}[ \t]+){10}\d{4}(?!\d)|(?<!\d)\d{44}(?!\d)",
            trecho
        )

        for candidato in candidatos:
            chave_limpa = re.sub(r"\s", "", candidato)

            if validar_chave_acesso(chave_limpa):
                chave_acesso = chave_limpa
                break

    return {
        "numero_nota": numero_nota,
        "chave_acesso": chave_acesso
    }

def decompor_chave_nfe(chave: str) -> dict | None:
    if not validar_chave_acesso(chave):
        return None

    chave = re.sub(r"\s", "", chave)

    return {
        "uf": chave[0:2],
        "ano_mes": chave[2:6],
        "cnpj_emitente": chave[6:20],
        "modelo": chave[20:22],
        "serie": str(int(chave[22:25])),
        "numero_nota": str(int(chave[25:34])),
        "tipo_emissao": chave[34:35]
    }

class DocumentoValidacao(BaseModel):
    fornecedor: Optional[str] = None
    cnpj: Optional[str] = None
    data_emissao: Optional[date] = None
    valor_total: Optional[float] = None
    texto_original: Optional[str] = None
    numero_nota: Optional[str] = None
    chave_acesso: Optional[str] = None
@app.post("/validar")

def validar_documento(documento: DocumentoValidacao):
    erros = []

    valor_extraido = None
    tipo_divergencia = None

    
    chave_fiscal_validada = None

    identificadores_pdf = extrair_identificadores_fiscais(
        documento.texto_original or ""
    )

    if validar_chave_acesso(documento.chave_acesso):
        chave_fiscal_validada = re.sub(
            r"\s", "", documento.chave_acesso
        )


    if chave_fiscal_validada is None:
        chave_fiscal_validada = identificadores_pdf["chave_acesso"]


    if not documento.fornecedor or not documento.fornecedor.strip():
        erros.append("Fornecedor ausente.")

    if not documento.cnpj:
        erros.append("CNPJ ausente.")
    else:
        cnpj_limpo = re.sub(r"\D", "", documento.cnpj)

        if len(cnpj_limpo) != 14:
            erros.append("CNPJ deve conter 14 dígitos.")

    if documento.data_emissao is None:
        erros.append("Data de emissão ausente.")

    if documento.valor_total is None or documento.valor_total <= 0:
        erros.append("Valor total ausente, zero ou negativo.")

    if not documento.texto_original or not documento.texto_original.strip():
        erros.append(
            "Texto original ausente. Conferência financeira não realizada."
        )
        tipo_divergencia = "Texto original ausente"
    else:
        valor_extraido = extrair_valor_servicos(
            documento.texto_original
        )

        if valor_extraido is None:
            erros.append(
                "Valor fiscal não identificado com segurança. Conferência necessária."
            )
            tipo_divergencia = "Valor não identificado"

        elif documento.valor_total is not None:
            if abs(documento.valor_total - valor_extraido) > 0.005:
                erros.append(
                    f"Valor divergente: IA informou R$ {documento.valor_total:.2f}, "
                    f"mas o PDF informa R$ {valor_extraido:.2f}."
                )
                tipo_divergencia = "Valor divergente"

    # Detectar conflito entre os identificadores da IA e do PDF
    numero_ia = re.sub(r"\D", "", documento.numero_nota or "")
    numero_pdf = identificadores_pdf["numero_nota"]

    if numero_ia and numero_pdf:
        if numero_ia.lstrip("0") != numero_pdf.lstrip("0"):
            erros.append(
                "Conflito fiscal: número da nota informado pela IA "
                "é diferente do número encontrado no PDF."
            )

    chave_ia = re.sub(r"\s", "", documento.chave_acesso or "")
    chave_pdf = identificadores_pdf["chave_acesso"]

    if chave_ia and chave_pdf and chave_ia != chave_pdf:
        erros.append(
            "Conflito fiscal: chave de acesso informada pela IA "
            "é diferente da chave validada no PDF."
        )
    
    # Conferir os dados internos da chave NF-e.
    dados_chave = (
        decompor_chave_nfe(chave_fiscal_validada)
        if chave_fiscal_validada
        else None
    )

    if dados_chave and dados_chave["modelo"] == "55":
        cnpj_documento = re.sub(r"\D", "", documento.cnpj or "")

        if cnpj_documento and (
            cnpj_documento != dados_chave["cnpj_emitente"]
        ):
            erros.append(
                "Conflito fiscal: CNPJ do fornecedor é "
                "diferente do CNPJ registrado na chave NF-e."
            )

        numero_pdf = identificadores_pdf["numero_nota"]

        if numero_pdf and (
            numero_pdf.lstrip("0") !=
            dados_chave["numero_nota"].lstrip("0")
        ):
            erros.append(
                "Conflito fiscal: número da nota no PDF "
                "é diferente do número registrado na chave NF-e."
            )

    return {
        "valido": len(erros) == 0,
        "erros": erros,
        "dados": documento.model_dump(mode="json"),
         "chave_fiscal_validada": chave_fiscal_validada,
         "identificadores_pdf": identificadores_pdf,
         "conferencia_financeira": {
            "valor_ia": documento.valor_total,
            "valor_pdf": valor_extraido,
            "tipo_divergencia": tipo_divergencia
        }
    }
