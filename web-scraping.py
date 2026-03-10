from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time


options = webdriver.ChromeOptions()
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)

driver = webdriver.Chrome(options=options)

try:
    driver.get("https://consulta-crf.caixa.gov.br/consultacrf/pages/consultaEmpregador.jsf")

    wait = WebDriverWait(driver, 20)
    
    inscricao_input = wait.until(EC.presence_of_element_located((By.ID, "mainForm:txtInscricao1")))
    cnpj = "96736350000190"
    inscricao_input.send_keys(cnpj)

    uf_element = driver.find_element(By.ID, "mainForm:uf")
    uf_select = Select(uf_element)
    uf_select.select_by_value("RJ")

    btn_consultar = driver.find_element(By.ID, "mainForm:btnConsultar")
    btn_consultar.click()

    print("Consulta enviada. Aguardando resultado...")
    
    time.sleep(5)
    
    corpo_pagina = driver.find_element(By.TAG_NAME, "body").text
    print("-" * 30)
    print("RESUMO DA PÁGINA:")
    print(corpo_pagina[:500])

except Exception as e:
    print(f"Ocorreu um erro: {e}")

finally:
    time.sleep(10)
    driver.quit()