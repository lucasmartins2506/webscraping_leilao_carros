import pandas as pd
from playwright.sync_api import sync_playwright
import time
import json
import random
import os

# ==============================================================================
# CONFIGURAÇÃO DA LLM (GEMINI)
# ==============================================================================
# Nota subre o Antigravity:
# Como scripts Python rodam de forma independente no seu sistema operacional, 
# eles não conseguem acessar "diretamente" a inteligência do Antigravity sem uma ponte.
# Por isso, utilizamos a biblioteca oficial do Gemini. Você pode gerar sua chave 
# de API gratuita em: https://aistudio.google.com/
#
# Se não quiser usar a API agora, a função usará um "mock" (simulação) no final.

import google.generativeai as genai

# COLOQUE SUA CHAVE DE API AQUI
GEMINI_API_KEY = "AIzaSyArCBXh_moRri6xO4xhrrQqOLXYCHNoyvk"

import warnings
warnings.filterwarnings('ignore') # Ocultar alertas de versão do python e de depreciação da lib original do google

if GEMINI_API_KEY and GEMINI_API_KEY != "COLOQUE_SUA_CHAVE_AQUI":
    genai.configure(api_key=GEMINI_API_KEY)
    
    # Busca automatica do modelo disponivel para essa chave e versao
    model_name = None
    try:
        modelos_disponiveis = []
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                modelos_disponiveis.append(m.name)
                
        # O modelo 'Pro' costuma exigir cartão de crédito (limite 0 no plano grátis).
        # Vamos buscar explicitamente pelo modelo 'Flash', que possui cota imensa e 100% gratuita.
        for m in modelos_disponiveis:
            if 'flash' in m:
                model_name = m.replace('models/', '')
                break
                
        # Se não achar flash, evita o 'pro' e pega alguma variante diferente disponível
        if not model_name:
            for m in modelos_disponiveis:
                if 'pro' not in m:
                    model_name = m.replace('models/', '')
                    break
                    
        # Se só sobrar outras coisas, tentamos o primeiro da lista
        if not model_name and len(modelos_disponiveis) > 0:
            model_name = modelos_disponiveis[0].replace('models/', '')
            
    except Exception as e:
        model_name = 'gemini-1.5-flash'
        
    print(f"Modelo conectado com sucesso: {model_name}")
    model = genai.GenerativeModel(model_name)
else:
    model = None

def analisar_carros_em_lote_com_llm(lista_carros):
    """
    Otimização: envia a lista inteira de uma vez para o Gemini avaliar.
    """
    if not model:
        print("  [!] Simulação ativada para o lote de carros.")
        for c in lista_carros:
            try:
                v_num = float(str(c['valor']).replace('.', '').replace(',', '.'))
            except:
                v_num = 0.0
            c["vale_a_pena"] = "Sim"
            c["valor_bom_para_proposta"] = f"R$ {v_num*0.6:.2f} (Simulado)"
        return lista_carros

    prompt = f"""
    Você é um especialista em leilão de veículos. Avalie a seguinte lista de carros em formato JSON:
    {json.dumps(lista_carros, ensure_ascii=False, indent=2)}

    Instruções para a lista:
    1. Para cada carro, avalie se "vale_a_pena" (Sim/Não) baseado na relação entre ano, km e o fato de ser de leilão.
    2. Para cada carro, sugira um "valor_bom_para_proposta" considerando que carros de leilão geralmente valem entre 50% a 70% da Tabela FIPE (estime de forma lógica para este modelo).
    
    Responda ESTRITAMENTE num formato JSON válido que seja um Array/Lista na EXATA MESMA ORDEM recebida. Não escreva mais nada além do JSON:
    [
        {{
            "vale_a_pena": "Sim",
            "valor_bom_para_proposta": "R$ Sugerido (Justificativa)"
        }},
        {{ ... }}
    ]
    """
    try:
        response = model.generate_content(prompt)
        texto = response.text.strip()
        
        if texto.startswith("```json"):
            texto = texto[7:]
        if texto.startswith("```"):
            texto = texto[3:]
        if texto.endswith("```"):
            texto = texto[:-3]
            
        dados_json = json.loads(texto.strip())
        
        # Fazendo a junção dos resultados da LLM com a lista original
        for i, analise in enumerate(dados_json):
            if i < len(lista_carros):
                lista_carros[i]["vale_a_pena"] = analise.get("vale_a_pena", "Erro (LLM)")
                lista_carros[i]["valor_bom_para_proposta"] = analise.get("valor_bom_para_proposta", "Erro (LLM)")
                
        return lista_carros
    except Exception as e:
        print(f"Erro na análise LLM em lote: {e}")
        # Retorna a lista intacta mas com a coluna de erro em caso de falha da API
        for c in lista_carros:
            c["vale_a_pena"] = "Falha na API"
            c["valor_bom_para_proposta"] = "Falha na API"
        return lista_carros

# ==============================================================================
# WEBSCRAPING COM PLAYWRIGHT
# ==============================================================================

def rolar_pagina_ate_o_fim(page):
    """
    Função para fazer scroll na página dinamicamente.
    Isso força o carregamento de imagens e itens (Lazy Loading/Infinite Scroll).
    """
    print("Rolando a página para carregar todos os elementos...")
    last_height = page.evaluate("document.body.scrollHeight")
    while True:
        page.keyboard.press("End")
        time.sleep(random.uniform(1.5, 3.0)) # Pausa aleatória estilo "humano"
        new_height = page.evaluate("document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

def extrair_dados_leilao(url):
    """
    Inicia o Playwright, acessa o URL informado, burla bloqueios simples,
    e coleta lotes de carros.
    """
    carros_extraidos = []
    
    with sync_playwright() as p:
        # Usando um diretório para salvar os cookies e sessão do navegador.
        # Assim, logando uma vez, os próximos acessos já estarão logados.
        USER_DIR = os.path.join(os.getcwd(), "sessao_playwright")
        
        # Iniciando o navegador (Chromium) com sessão persistente. Headless=False para o login visual.
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DIR,
            headless=False,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768}
        )
        
        # Como é um contexto persistente, ele já vem com uma página aberta
        page = context.pages[0] if context.pages else context.new_page()
        
        print(f"Acessando url: {url}")
        page.goto(url, wait_until="networkidle")
        
        print("\n" + "="*60)
        print("⚠️ ATENÇÃO: Se o site redirecionou para uma tela de LOGIN,")
        print("faça o login manualmente agora na janela do navegador que abriu.")
        print("Sua sessão será salva. Nas próximas vezes, você não precisará logar!")
        print("Após estar logado e vendo os carros do leilão na tela,")
        input("👉 VOLTE AQUI NO TERMINAL E APERTE [ENTER] PARA EXTRAIR... ")
        print("="*60 + "\n")
        
        # RECUPERA O CONTEXTO: Após o login, a página costuma redirecionar ou mudar a estrutura principal.
        # Nós forçamos ele a voltar para a exata URL do leilão e pedimos pra esperar ela carregar 100%.
        print("Recarregando a página do leilão para evitar erros de contexto...")
        try:
            page.goto(url, wait_until="networkidle")
            page.wait_for_timeout(3000)
        except Exception as e:
            print(f"Aviso de navegação (seguro prosseguir): {e}")
            
        # Faz uma pausa inicial aleatória
        time.sleep(random.uniform(2, 4))
        
        # Tratamento de scroll automático
        rolar_pagina_ate_o_fim(page)
        
        # Muitos leilões usam '.card', '.box', 'mat-card' ou tags de grid.
        seletor_lotes = "div.card, article, div[class*='lote'], div[class*='box'], mat-card, .vehicle-card" 
        
        elementos_lote = page.locator(seletor_lotes).all()
        print(f"Foram encontrados {len(elementos_lote)} possíveis lotes na tela.")
        
        if len(elementos_lote) == 0:
            print("Nenhum lote foi encontrado! Pode haver um bloqueio de Cloudflare ou seletores diferentes.")
            print("Salvando o HTML que o robô está enxergando no arquivo 'debug_pagina.html' p/ análise.")
            with open("debug_pagina.html", "w", encoding="utf-8") as f:
                f.write(page.content())
        
        for lote in elementos_lote:
            try:
                # ----------------------------------------------------
                # SELETORES SIMULADOS - AJUSTE CONFORME O HTML DO SITE
                # ----------------------------------------------------
                
                # NOME / MODELO
                # Tentativas de buscar o titulo (h2, h3, ou class de titulo)
                nome = "Não informado"
                if lote.locator("h2, h3, .title, [class*='nome']").count() > 0:
                    nome = lote.locator("h2, h3, .title, [class*='nome']").first.inner_text().strip()
                
                # ANO
                ano = "0000"
                for sel in [r"text=/20\d{2}/i", ".ano", "[class*='ano']", "[class*='year']"]:
                    if lote.locator(sel).count() > 0:
                        ano = lote.locator(sel).first.inner_text().strip()
                        break
                
                # KM
                km = "0"
                for sel in [r"text=/km/i", ".km", "[class*='km']", "[class*='quilometragem']"]:
                    if lote.locator(sel).count() > 0:
                        km = lote.locator(sel).first.inner_text().strip()
                        break
                        
                # VALOR ATUAL (LANCE)
                valor = "0.00"
                for sel in [r"text=/R\$/i", ".valor", "[class*='valor']", "[class*='lance']"]:
                    if lote.locator(sel).count() > 0:
                        valor = lote.locator(sel).first.inner_text().strip()
                        valor = valor.replace("R$", "").strip()
                        break
                     
                # Ignorar capturas perfeitamente vazias que podem não ser carros
                if nome == "Não informado" and valor == "0.00":
                    continue
                
                print(f"Extraído -> {nome} | Ano: {ano} | KM: {km} | R$ {valor}")
                
                carros_extraidos.append({
                    "nome": nome,
                    "ano": ano,
                    "km": km,
                    "valor": valor
                })
                
            except Exception as e:
                print(f"Erro ao extrair dados de um lote: {e}")
                
        context.close()
        return carros_extraidos

# ==============================================================================
# FLUXO PRINCIPAL
# ==============================================================================
if __name__ == "__main__":
    url_alvo = "https://www.guariveiculos.com.br/eventos/143"
    
    # 1. Scraping dos Dados
    print("--- INICIANDO COLETA DE DADOS ---")
    lista_de_carros = extrair_dados_leilao(url_alvo)
    
    if not lista_de_carros:
        print("Nenhum dado foi capturado. Saindo...")
        exit()

    # 2. Processamento (Análise LLM e Dataframe em Batch)
    print("\n--- INICIANDO A ANÁLISE COM A LLM (GEMINI) EM LOTE ---")
    print(f"Enviando {len(lista_de_carros)} carros de uma única vez para otimizar requisições!\n")
    
    dados_proc = analisar_carros_em_lote_com_llm(lista_de_carros)
    
    # 3. Gerando Dataframe do Pandas
    df_carros = pd.DataFrame(dados_proc)
    
    # Exibiçao no Terminal
    print("\n[ VISUALIZAÇÃO DOS DADOS (PANDAS) ]")
    print(df_carros.head())
    
    # 4. Salvando em Excel
    ARQUIVO_SAIDA = "carros_leilao.xlsx"
    df_carros.to_excel(ARQUIVO_SAIDA, index=False)
    
    print(f"\n✅ Finalizado! Dados salvos com sucesso no arquivo: {ARQUIVO_SAIDA}")
