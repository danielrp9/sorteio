# Deploy no PythonAnywhere

Guia objetivo para publicar o projeto **Amigo Secreto** no [PythonAnywhere](https://www.pythonanywhere.com/) com Django, SQLite e arquivos estáticos configurados.

---

## 1. Enviar o código e criar o ambiente virtual

Abra um **Bash console** no PythonAnywhere e execute:

```bash
cd ~
# Caso use git, faça o clone ou envie os arquivos para ~/sorteio
cd ~/sorteio

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

---

## 2. Banco de dados SQLite e arquivos estáticos

Ainda com o ambiente virtual ativado (`source .venv/bin/activate`):

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

Isso criará o arquivo `db.sqlite3` e reunirá os arquivos estáticos (incluindo `sorteio/css/editorial.css` e os estáticos do Django Admin) na pasta `~/sorteio/staticfiles`.

---

## 3. Criar a Web App (Manual Configuration)

No painel do PythonAnywhere:

1. Vá em **Web** → **Add a new web app**.
2. Escolha **Manual configuration** (não use o wizard padrão antigo) e selecione a versão de **Python** correspondente ao `.venv` (ex: Python 3.12).
3. Na seção **Virtualenv**, informe o caminho completo:
   ```text
   /home/SEU_USUARIO/sorteio/.venv
   ```
4. Na seção **Code → Source code**, informe:
   ```text
   /home/SEU_USUARIO/sorteio
   ```

---

## 4. Configurar o arquivo WSGI

Clique no link do **WSGI configuration file** (ex: `/var/www/SEU_USUARIO_pythonanywhere_com_wsgi.py`), substitua todo o conteúdo pelo modelo abaixo ajustando `SEU_USUARIO` e uma `DJANGO_SECRET_KEY` forte:

```python
import os
import sys

# Caminho raiz do projeto Django
path = "/home/SEU_USUARIO/sorteio"
if path not in sys.path:
    sys.path.insert(0, path)

# Variáveis de ambiente de produção
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["DJANGO_DEBUG"] = "False"
os.environ["DJANGO_SECRET_KEY"] = "gere-uma-chave-aleatoria-longa-e-segura-aqui"
os.environ["DJANGO_ALLOWED_HOSTS"] = "SEU_USUARIO.pythonanywhere.com"
os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = "https://SEU_USUARIO.pythonanywhere.com"

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

> **Dica:** para gerar uma `SECRET_KEY` segura no terminal do PythonAnywhere, rode:
> `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`

---

## 5. Configurar Arquivos Estáticos (Static files)

Na aba **Web**, desça até **Static files** e adicione o mapeamento:

| URL | Directory |
| :--- | :--- |
| `/static/` | `/home/SEU_USUARIO/sorteio/staticfiles` |

> **Observação:** O Tailwind CSS é carregado via CDN diretamente no `base.html`, evitando build de Node.js/npm no servidor. O mapeamento `/static/` garante o carregamento rápido do `editorial.css` local e dos recursos do `/admin/`.

---

## 6. Finalizar

1. No topo da aba **Web**, clique no botão verde **Reload SEU_USUARIO.pythonanywhere.com**.
2. Ative **Force HTTPS** na seção *Security* da aba **Web** para garantir que o botão **Copiar Link** (`navigator.clipboard`) funcione perfeitamente em todos os navegadores móveis.
3. Acesse `https://SEU_USUARIO.pythonanywhere.com/` e crie seu primeiro sorteio.
