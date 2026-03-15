import requests
from bs4 import BeautifulSoup
import re

def extrair_crf_caixa(cnpj):
    session = requests.Session()
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.3.1 Safari/605.1.15',
        'Accept': '*/*',
        'Accept-Language': 'en-GB,en-US;q=0.9,en;q=0.8',
        'Origin': 'https://consulta-crf.caixa.gov.br',
        'Referer': 'https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf',
        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'
    }

    url_consulta = "https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf"
    url_regularidade = "https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaRegularidade.jsf"

    try:
        # --- PASSO 1: GET Inicial ---
        print("Acessando página inicial...")
        res_init = session.get(url_consulta, headers=headers)
        soup_init = BeautifulSoup(res_init.text, 'html.parser')
        view_state_1 = soup_init.find("input", {"name": "javax.faces.ViewState"})['value']

        # --- PASSO 2: POST de Consulta (CNPJ) ---
        print(f"Consultando CNPJ: {cnpj}...")
        payload_1 = {
            'AJAXREQUEST': '_viewRoot',
            'mainForm:tipoEstabelecimento': '1',
            'mainForm:txtInscricao1': cnpj,
            'mainForm:uf': '',
            'mainForm': 'mainForm',
            'autoScroll': '',
            'javax.faces.ViewState': view_state_1,
            'mainForm:btnConsultar': 'mainForm:btnConsultar'
        }
        
        res_step2 = session.post(url_consulta, headers=headers, data=payload_1)
        soup_step2 = BeautifulSoup(res_step2.text, 'html.parser')
        view_state_2 = soup_step2.find("input", {"name": "javax.faces.ViewState"})['value']

        # --- PASSO 3: POST para Obter o Certificado ---
        print("Solicitando emissão do certificado...")
        payload_2 = {
            'AJAXREQUEST': '_viewRoot',
            'mainForm:codAtivo': '',
            'mainForm:listEmpFpas': 'true',
            'mainForm:hidCodPessoa': '0',
            'mainForm:hidCodigo': '0',
            'mainForm:hidDescricao': '',
            'mainForm': 'mainForm',
            'autoScroll': '',
            'javax.faces.ViewState': view_state_2,
            'mainForm:j_id51': 'mainForm:j_id51'
        }

        res_final = session.post(url_regularidade, headers=headers, data=payload_2)
        
        # --- PASSO 4: Extração Robusta ---
        if "Certificado de Regularidade do FGTS" in res_final.text:
            print("\n--- DADOS LOCALIZADOS ---")
            # Usamos lxml se disponível, senão html.parser
            soup_final = BeautifulSoup(res_final.text, 'html.parser')

            # Função de busca melhorada usando Regex para ignorar espaços e acentos
            def find_by_label(text_query):
                label = soup_final.find(lambda tag: tag.name == "label" and text_query in tag.text)
                if label:
                    # Tenta achar o próximo span.valor ou o texto seguinte
                    proximo_valor = label.find_next("span", class_="valor")
                    if proximo_valor:
                        return proximo_valor.text.strip()
                return None

            # Extração de campos simples
            razao = find_by_label("Razão Social")
            inscricao = find_by_label("Inscrição")
            
            # Extração de Número do Certificado (procurando no texto do span)
            numero_cert = "Não encontrado"
            span_label_num = soup_final.find("span", string=re.compile(r"Certificado Número", re.IGNORECASE))
            if span_label_num:
                # O número costuma ser o próximo span.valor
                valor_num = span_label_num.find_next("span", class_="valor")
                if valor_num:
                    numero_cert = valor_num.text.strip()

            # Extração de Validade (lógica via regex no texto todo se o label falhar)
            validade = "Não encontrada"
            validade_match = re.search(r"Validade:.*?(\d{2}/\d{2}/\d{4}\s+a\s+\d{2}/\d{2}/\d{4})", res_final.text, re.DOTALL)
            if validade_match:
                validade = validade_match.group(1)

            print(f"Razão Social: {razao}")
            print(f"Inscrição:    {inscricao}")
            print(f"Certificado:  {numero_cert}")
            print(f"Validade:     {validade}")
            
        else:
            print("Erro: A página retornada não contém os dados do certificado.")

    except Exception as e:
        print(f"Falha no script: {e}")

if __name__ == "__main__":
    # Removemos pontuação do CNPJ caso exista
    cnpj_limpo = "60701190000104"
    extrair_crf_caixa(cnpj_limpo)