# Amigo Secreto

Aplicação web mobile-first desenvolvida com **Python**, **Django**, **SQLite** e **Tailwind CSS (via CDN)** para organizar sorteios de Amigo Secreto sem necessidade de cadastro dos participantes.

## Funcionalidades

- **Criação do sorteio (`/`)**: nome do evento, teto de gastos em `R$`, senha de administração e lista dinâmica de participantes (mínimo 3).
- **Ciclo único fechado**: o algoritmo (`realizar_sorteio_ciclo_unico`) garante que ninguém tire a si mesmo e que todos formem um único ciclo fechado, evitando subgrupos isolados.
- **Painel do Organizador (`/painel/<uuid_admin>/`)**: protegido por senha via sessão, com privacidade estrita (nunca exibe quem tirou quem), botões de **Copiar Link**, **Enviar no WhatsApp**, status discreto (`Ainda não abriu` / `Visualizado`), gerenciamento de participantes e **Refazer Sorteio**.
- **Tela de Revelação (`/revelar/<uuid_participante>/`)**: card interativo que oculta o nome sorteado inicialmente e registra `visualizado = True` ao tocar para revelar.

## Executar localmente

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Para rodar os testes:

```bash
python manage.py test
```

## Deploy no PythonAnywhere

Consulte as instruções completas de WSGI e arquivos estáticos em [DEPLOY_PYTHONANYWHERE.md](./DEPLOY_PYTHONANYWHERE.md).
