import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
import time
from datetime import datetime
import urllib3

# --- CONFIGURAÇÃO ---
USAR_PROXY = False  # Altere para True quando quiser usar o proxy
URL_PROXY = "http://proxynew.itau:8080"
# --------------------

# Desabilita avisos de SSL
urllib3.disable_warnings()

def extrair_crf_caixa(cnpj, proxy=None, max_tentativas=10):
    session = requests.Session()
    
    # Só configura o proxy se o parâmetro for passado
    if proxy:
        session.proxies = {"http": proxy, "https": proxy}
    
    session.verify = False
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.3.1 Safari/605.1.15',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
        'Origin': 'https://consulta-crf.caixa.gov.br',
        'Referer': 'https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf',
        'Content-Type': 'application/x-www-form-urlencoded'
    }

    url_consulta = "https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf"
    url_regularidade = "https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaRegularidade.jsf"

    for tentativa in range(1, max_tentativas + 1):
        try:
            # --- PASSO 1: GET Inicial ---
            res_init = session.get(url_consulta, headers=headers, timeout=20, allow_redirects=True)
            
            if res_init.status_code == 302 or "captcha" in res_init.text.lower():
                print(f"  [!] Bloqueio/Captcha detectado (Tentativa {tentativa}). Aguardando...")
                time.sleep(15 * tentativa)
                continue

            soup_init = BeautifulSoup(res_init.text, 'html.parser')
            vs_input = soup_init.find("input", {"name": "javax.faces.ViewState"})
            if not vs_input: continue
            view_state_1 = vs_input['value']

            # --- PASSO 2: POST de Consulta ---
            payload_1 = {
                'AJAXREQUEST': '_viewRoot',
                'mainForm:tipoEstabelecimento': '1',
                'mainForm:txtInscricao1': cnpj,
                'mainForm:uf': '',
                'mainForm': 'mainForm',
                'javax.faces.ViewState': view_state_1,
                'mainForm:btnConsultar': 'mainForm:btnConsultar'
            }
            
            res_step2 = session.post(url_consulta, headers=headers, data=payload_1, timeout=20)
            
            soup_step2 = BeautifulSoup(res_step2.text, 'html.parser')
            vs_input2 = soup_step2.find("input", {"name": "javax.faces.ViewState"})
            if not vs_input2: continue
            view_state_2 = vs_input2['value']

            # --- PASSO 3: POST Certificado ---
            payload_2 = {
                'AJAXREQUEST': '_viewRoot',
                'mainForm:codAtivo': '',
                'mainForm:listEmpFpas': 'true',
                'mainForm:hidCodPessoa': '0',
                'mainForm:hidCodigo': '0',
                'mainForm:hidDescricao': '',
                'mainForm': 'mainForm',
                'javax.faces.ViewState': view_state_2,
                'mainForm:j_id51': 'mainForm:j_id51'
            }

            res_final = session.post(url_regularidade, headers=headers, data=payload_2, timeout=20)
            
            # --- PASSO 4: Extração ---
            if "Certificado de Regularidade do FGTS" in res_final.text:
                soup_final = BeautifulSoup(res_final.text, 'html.parser')

                def find_by_label(text_query):
                    label = soup_final.find(lambda tag: tag.name == "label" and text_query.lower() in tag.text.lower())
                    if label:
                        v = label.find_next("span", class_="valor")
                        if v: return v.text.strip()
                    return None

                razao = find_by_label("Razão Social")
                inscricao_res = find_by_label("Inscrição")
                
                numero_cert = "Não encontrado"
                span_num = soup_final.find("span", string=re.compile(r"Certificado Número", re.IGNORECASE))
                if span_num:
                    v_num = span_num.find_next("span", class_="valor")
                    if v_num: numero_cert = v_num.text.strip()

                validade = "Não encontrada"
                validade_match = re.search(r"Validade:.*?(\d{2}/\d{2}/\d{4}\s+a\s+\d{2}/\d{2}/\d{4})", res_final.text, re.DOTALL)
                if validade_match: validade = validade_match.group(1)

                return {
                    "situacao": "REGULAR",
                    "razao_social": razao,
                    "inscricao": inscricao_res,
                    "numero_certificado": numero_cert,
                    "validade": validade,
                    "sucesso": True
                }
            else:
                if "não está regular" in res_final.text.lower():
                    return {"situacao": "IRREGULAR", "sucesso": True}
                time.sleep(5)

        except Exception as e:
            print(f"  [!] Erro na tentativa {tentativa}: {e}")
            time.sleep(5)

    return {"situacao": "ERRO/FALHA", "sucesso": False}

def processar():
    try:
        # Ajustado para o delimitador ';' do seu arquivo e dtype str para preservar zeros
        df_entrada = pd.read_csv('cnpjs.csv', header=None, sep=';', dtype=str)
        
        # Filtra apenas o que for número para ignorar linhas de cabeçalho vazias (;;;;)
        lista_bruta = df_entrada[0].dropna().tolist()
        lista_cnpjs = [re.sub(r"\D", "", str(c)) for c in lista_bruta if re.sub(r"\D", "", str(c))]
        
    except Exception as e:
        print(f"Erro ao ler CSV: {e}")
        return

    # Define o valor do proxy baseado na constante definida no topo
    proxy_para_uso = URL_PROXY if USAR_PROXY else None

    resultados = []
    print(f"Iniciando consulta de {len(lista_cnpjs)} empresas...")
    print(f"Usando Proxy: {'SIM (' + URL_PROXY + ')' if USAR_PROXY else 'NÃO'}\n")

    for cnpj in lista_cnpjs:
        print(f"[*] Processando: {cnpj}")
        
        res = extrair_crf_caixa(cnpj, proxy=proxy_para_uso)
        
        res['cnpj_entrada'] = cnpj
        res['data_hora_consulta'] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        
        resultados.append(res)
        print(f"    > Status: {res.get('situacao')} | Validade: {res.get('validade', 'N/A')}")
        
        time.sleep(5)

    # Exportação para Excel
    if resultados:
        df_final = pd.DataFrame(resultados)
        cols = ['data_hora_consulta', 'cnpj_entrada', 'situacao', 'validade', 'numero_certificado', 'razao_social', 'inscricao']
        df_final = df_final[[c for c in cols if c in df_final.columns]]
        
        nome_arquivo = f"Relatorio_CRF_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        df_final.to_excel(nome_arquivo, index=False)
        print(f"\n[OK] Concluído! Planilha gerada: {nome_arquivo}")

if __name__ == "__main__":
    processar()