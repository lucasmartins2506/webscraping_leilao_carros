# Web Scraping de Veículos em Leilão com Análise Inteligente via IA (Gemini)

Este projeto realiza a extração automática (web scraping) de dados de veículos em sites de leilão utilizando **Playwright** e realiza análises preditivas/comerciais em lote sobre as oportunidades utilizando a API do **Google Gemini**.

## 🚀 Funcionalidades

1. **Web Scraping Dinâmico e Robusto:**
   * Utiliza **Playwright** em modo persistente (`launch_persistent_context`), salvando os cookies e sessões de login na pasta `sessao_playwright/`. Isso significa que você só precisa fazer o login manualmente uma única vez; nas próximas execuções, o acesso será automático.
   * Executa rolagens automáticas na página para garantir o carregamento sob demanda (lazy loading) dos elementos dinâmicos.
   * Contorna bloqueios simples utilizando User-Agents customizados.

2. **Extração de Dados Estruturados:**
   * Coleta: Nome/Modelo do veículo, Ano, Quilometragem (KM) e Valor atual do lance.

3. **Análise de Lote Inteligente via Gemini:**
   * Envia os carros de uma só vez (otimização de cota/batching) para o Gemini para gerar duas novas informações:
     1. **`vale_a_pena`**: Avaliação de custo-benefício baseada em ano, km e valor (Sim/Não).
     2. **`valor_bom_para_proposta`**: Sugestão de valor de lance ideal (estimando entre 50% e 70% da FIPE do veículo).
   * **Auto-Discovery de Modelos:** O script lista dinamicamente os modelos disponíveis em sua conta da API e escolhe automaticamente modelos gratuitos de alta cota (da linha `flash` como `gemini-1.5-flash`), evitando erros 404 e cotas zeradas (comuns ao tentar usar a linha `pro` sem faturamento configurado).

4. **Exportação Formatada:**
   * Gera um relatório estruturado em Excel (`carros_leilao.xlsx`) contendo as colunas: `nome`, `ano`, `km`, `valor`, `vale_a_pena`, `valor_bom_para_proposta`.

---

## 🛠️ Pré-requisitos

Certifique-se de ter o Python 3.10 ou superior instalado. Instale as bibliotecas necessárias rodando:

```bash
pip install playwright pandas openpyxl google-generativeai
playwright install chromium
```

---

## 🔑 Configuração da API do Gemini

1. Acesse o [Google AI Studio](https://aistudio.google.com/) e gere uma chave de API gratuita.
2. No arquivo `scraper_leilao.py`, insira sua chave de API na variável:
   ```python
   GEMINI_API_KEY = "SUA_CHAVE_API_AQUI"
   ```
   *Caso nenhuma chave seja inserida, o script rodará em modo simulação (Mock) gerando lances e análises fictícias automaticamente.*

---

## 📖 Como Rodar

1. No terminal, execute o script:
   ```bash
   python scraper_leilao.py
   ```
2. Uma janela do navegador irá abrir. Caso o site solicite login, **realize o login manualmente**.
3. Assim que estiver logado e vendo os lotes de carros, volte ao terminal e pressione **`[ENTER]`**.
4. O script fará o scroll automático, extrairá os dados, enviará à API do Gemini e gerará o arquivo **`carros_leilao.xlsx`** no mesmo diretório.
