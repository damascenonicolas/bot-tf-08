import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def executar_bot():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    
    driver = webdriver.Chrome(options=options)
    
    try:
        driver.get("https://www.harrypotter.com/pt/login")
        time.sleep(3)

        driver.get("https://harrypottershop.com/collections/gifts/Under-$10")
        
        print("\n[ATENÇÃO] Se aparecer alguma verificação de segurança (Cloudflare/Captcha) na janela do navegador, resolva-a agora!")
        print("O bot aguardará 15 segundos para você navegar ou liberar a página, se necessário...\n")
        time.sleep(15)

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 3);")
        time.sleep(3)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 1.5);")
        time.sleep(3)

        elementos_produtos = driver.find_elements(By.CSS_SELECTOR, ".card, li.grid__item, .product-card, div[data-product-id]")
        
        lista_produtos = []

        for item in elementos_produtos:
            try:
                texto = item.text.strip()
                if not texto:
                    continue
                
                linhas = [l.strip() for l in texto.split("\n") if l.strip()]
                
                titulo = ""
                preco = ""
                
                for linha in linhas:
                    if "$" in linha or "USD" in linha or "€" in linha or "£" in linha:
                        preco = linha
                        break
                
                candidatos = [l for l in linhas if l != preco and len(l) > 2 and "add" not in l.lower() and "sale" not in l.lower()]
                if candidatos:
                    titulo = candidatos[0]
                
                if titulo and preco:
                    prod = {
                        "titulo": titulo.split("\n")[0],
                        "Preço": preco.split("\n")[0]
                    }
                    if prod not in lista_produtos:
                        lista_produtos.append(prod)
            except Exception:
                continue

        print("\n" + "="*40)
        print(" 📊 RESULTADOS DA COLEÇÃO 'UNDER $10'")
        print("="*40)
        
        if lista_produtos:
            for idx, prod in enumerate(lista_produtos, 1):
                print(f"{idx}. Título: {prod['titulo']} | Preço: {prod['Preço']}")
            print("="*40)
            print(f"✅ Quantidade total coletada: {len(lista_produtos)} produtos.")
        else:
            print("⚠️ Nenhum produto capturado. A página pode estar bloqueando o acesso automatizado.")

    except Exception as e:
        print(f"[ERRO] Ocorreu um erro: {e}")
        
    finally:
        input("\nPressione ENTER para fechar o navegador...")
        driver.quit()

if __name__ == "__main__":
    executar_bot()