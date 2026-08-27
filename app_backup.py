import sqlite3
import json
import time
import random
import string
import requests
from flask import Flask, render_template_string, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = 'chave-secreta-aleatoria'

# Configurações (substitua se necessário)
API_TOKEN = '8912637716:AAEuLxxwMU86twUcrP7-0kKgKTiNCif12yY'
ADMIN_USER_ID = 8917294675
CHAT_ID_NOTIFICACOES = -1004318574426
ENDERECO_BTC = 'bc1qe0ywvc6lq768ejcg7hp4rf2v9j8qd08w9xsu3g'
ENDERECO_USDT = '0x44cab4df7F829C75C4CC5237B92FF08170c69bDC'
ENDERECO_ETH = '0x44cab4df7F829C75C4CC5237B92FF08170c69bDC'
BASE_TELEGRAM = f"https://api.telegram.org/bot{API_TOKEN}"

DB_NAME = '/data/data/com.termux/files/home/gorrila_bot/loja.db'  # Caminho absoluto para a base do bot

# ---------- Funções de base de dados ----------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS produtos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT,
        preco_chf REAL,
        categoria TEXT,
        file_id TEXT,
        tipo_midia TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS opcoes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        produto_id INTEGER,
        nome TEXT,
        preco_chf REAL,
        FOREIGN KEY(produto_id) REFERENCES produtos(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pedidos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        total_chf REAL,
        status TEXT DEFAULT 'pendente',
        charge_id TEXT,
        endereco_btc TEXT,
        endereco_usdt TEXT,
        endereco_eth TEXT,
        endereco_entrega TEXT,
        moeda_pagamento TEXT,
        codigo_pedido TEXT,
        hora_solicitacao_entrega TEXT,
        cripto_selecionada TEXT,
        data_criacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS midias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        produto_id INTEGER,
        file_id TEXT,
        tipo TEXT,
        ordem INTEGER DEFAULT 0,
        FOREIGN KEY(produto_id) REFERENCES produtos(id)
    )''')
    conn.commit()
    conn.close()

init_db()

def get_produtos(categoria=None):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    if categoria:
        c.execute("SELECT id, nome, preco_chf, categoria FROM produtos WHERE categoria=?", (categoria,))
    else:
        c.execute("SELECT id, nome, preco_chf, categoria FROM produtos")
    produtos = []
    for row in c.fetchall():
        produto_id = row[0]
        c.execute("SELECT file_id, tipo, ordem FROM midias WHERE produto_id=? ORDER BY ordem ASC", (produto_id,))
        midias = [{'file_id': m[0], 'tipo': m[1], 'ordem': m[2]} for m in c.fetchall()]
        produtos.append({
            'id': row[0],
            'nome': row[1],
            'preco_chf': row[2],
            'categoria': row[3],
            'midias': midias
        })
    conn.close()
    return produtos

def get_opcoes(produto_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, nome, preco_chf FROM opcoes WHERE produto_id=?", (produto_id,))
    opcoes = [{'id': row[0], 'nome': row[1], 'preco_chf': row[2]} for row in c.fetchall()]
    conn.close()
    return opcoes

def get_produto(produto_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, nome, preco_chf, categoria FROM produtos WHERE id=?", (produto_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {'id': row[0], 'nome': row[1], 'preco_chf': row[2], 'categoria': row[3]}
    return None

def enviar_mensagem(chat_id, texto, reply_markup=None, parse_mode=None):
    data = {'chat_id': chat_id, 'text': texto}
    if reply_markup:
        data['reply_markup'] = json.dumps(reply_markup)
    if parse_mode:
        data['parse_mode'] = parse_mode
    try:
        resp = requests.post(f"{BASE_TELEGRAM}/sendMessage", json=data, timeout=10)
        return resp.json()
    except Exception as e:
        print(f"Erro ao enviar mensagem: {e}")
        return None

# ---------- Templates HTML ----------
BASE_HTML = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gorrilaz Terpz</title>
    <style>
        body { font-family: Arial, sans-serif; background: #f5f5f5; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; }
        .card { background: white; border-radius: 10px; padding: 15px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .btn { display: inline-block; background: #007bff; color: white; padding: 10px 15px; border-radius: 5px; text-decoration: none; margin: 5px; }
        .btn:hover { background: #0056b3; }
        .product-img { max-width: 100%; height: auto; border-radius: 8px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 15px; }
        .opcao { display: block; margin: 5px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🦍 Gorrilaz Terpz – 24H Delivery 🇨🇭</h1>
        <hr>
        {% block content %}{% endblock %}
    </div>
</body>
</html>
'''

INDEX_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>📂 Choose your vibe:</h2>
    <ul>
        <li><a href="/categoria/weed">🌱 Top-Weeds</a></li>
        <li><a href="/categoria/hash">⛽ Hash & Melts</a></li>
        <li><a href="/categoria/vapes">💨 Vape & Puffs</a></li>
        <li><a href="/categoria/extracts">🧪 Pure Extracts</a></li>
        <li><a href="/categoria/edibles">🍬 Edibles</a></li>
    </ul>
''')

CATEGORIA_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>{{ categoria_nome }}</h2>
    <div class="grid">
        {% for p in produtos %}
        <div class="card">
            <a href="/produto/{{ p.id }}">
                {% if p.midias %}
                    <img class="product-img" src="https://api.telegram.org/file/bot{{ api_token }}/{{ p.midias[0].file_id }}" alt="{{ p.nome }}">
                {% else %}
                    <p>Sem imagem</p>
                {% endif %}
                <h3>{{ p.nome }}</h3>
            </a>
        </div>
        {% endfor %}
    </div>
    <p><a href="/" class="btn">↩️ Go Back</a></p>
''')

PRODUTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>{{ produto.nome }}</h2>
    <div class="card">
        <form method="POST" action="/carrinho">
            <h3>Escolha a opção:</h3>
            {% for opcao in opcoes %}
            <label class="opcao">
                <input type="radio" name="opcao_id" value="{{ opcao.id }}" required>
                {{ opcao.nome }} - CHF {{ "%.2f"|format(opcao.preco_chf) }}
            </label><br>
            {% endfor %}
            <button type="submit" class="btn">Adicionar ao carrinho</button>
        </form>
    </div>
    <p><a href="/categoria/{{ produto.categoria }}" class="btn">↩️ Go Back</a></p>
''')

CARRINHO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>🛒 Seu carrinho</h2>
    {% if itens %}
        <ul>
        {% for item in itens %}
            <li>{{ item.qtd }}x {{ item.produto_nome }} ({{ item.opcao_nome }}) - CHF {{ "%.2f"|format(item.subtotal) }}</li>
        {% endfor %}
        </ul>
        <h3>Total: CHF {{ "%.2f"|format(total) }}</h3>
        <a href="/checkout" class="btn">🔒 Checkout</a>
    {% else %}
        <p>Seu carrinho está vazio.</p>
    {% endif %}
    <p><a href="/" class="btn">↩️ Go Back</a></p>
''')

CHECKOUT_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>📦 Checkout</h2>
    <form method="POST">
        <label>Morada completa:</label><br>
        <textarea name="morada" rows="3" required></textarea><br><br>
        <button type="submit" class="btn">Continuar para pagamento</button>
    </form>
''')

PAGAMENTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>💰 Pagamento</h2>
    <p>Total: CHF {{ total }}</p>
    <p>Código do pedido: {{ codigo }}</p>
    <p>Escolha a criptomoeda:</p>
    <a href="/pagar/btc" class="btn">BTC</a>
    <a href="/pagar/usdt" class="btn">USDT</a>
    <a href="/pagar/eth" class="btn">ETH</a>
''')

PAGAMENTO_CRIPTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>Pagamento com {{ cripto }}</h2>
    <p>Envie o valor para o endereço:</p>
    <p><code>{{ endereco }}</code></p>
    <p>Depois de pagar, clique abaixo:</p>
    <form method="POST" action="/solicitar_entrega">
        <input type="hidden" name="codigo" value="{{ codigo }}">
        <button type="submit" class="btn">✅ Já paguei / Solicitar entrega</button>
    </form>
''')

# ---------- Rotas ----------
@app.route('/')
def index():
    return render_template_string(INDEX_HTML)

@app.route('/categoria/<categoria>')
def categoria(categoria):
    nomes = {'weed':'🌱 Top-Weeds','hash':'⛽ Hash & Melts','vapes':'💨 Vape & Puffs','extracts':'🧪 Pure Extracts','edibles':'🍬 Edibles'}
    produtos = get_produtos(categoria)
    return render_template_string(CATEGORIA_HTML, categoria_nome=nomes.get(categoria, categoria), produtos=produtos, api_token=API_TOKEN)

@app.route('/produto/<int:produto_id>')
def produto(produto_id):
    produto = get_produto(produto_id)
    if not produto:
        return "Produto não encontrado", 404
    opcoes = get_opcoes(produto_id)
    return render_template_string(PRODUTO_HTML, produto=produto, opcoes=opcoes)

@app.route('/carrinho', methods=['POST'])
def adicionar_carrinho():
    opcao_id = request.form.get('opcao_id')
    carrinho = session.get('carrinho', {})
    carrinho[opcao_id] = carrinho.get(opcao_id, 0) + 1
    session['carrinho'] = carrinho
    return redirect(url_for('ver_carrinho'))

@app.route('/carrinho')
def ver_carrinho():
    carrinho = session.get('carrinho', {})
    itens = []
    total = 0
    for opcao_id, qtd in carrinho.items():
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT o.nome, o.preco_chf, p.nome FROM opcoes o JOIN produtos p ON o.produto_id=p.id WHERE o.id=?", (opcao_id,))
        row = c.fetchone()
        conn.close()
        if row:
            subtotal = row[1] * qtd
            itens.append({'opcao_id': opcao_id, 'opcao_nome': row[0], 'produto_nome': row[2], 'qtd': qtd, 'preco': row[1], 'subtotal': subtotal})
            total += subtotal
    return render_template_string(CARRINHO_HTML, itens=itens, total=total)

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'POST':
        morada = request.form.get('morada')
        carrinho = session.get('carrinho', {})
        total = 0
        itens_desc = []
        for opcao_id, qtd in carrinho.items():
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT o.nome, o.preco_chf, p.nome FROM opcoes o JOIN produtos p ON o.produto_id=p.id WHERE o.id=?", (opcao_id,))
            row = c.fetchone()
            conn.close()
            if row:
                subtotal = row[1] * qtd
                itens_desc.append(f"{qtd}x {row[2]} ({row[0]})")
                total += subtotal
        codigo = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        charge_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT INTO pedidos (total_chf, status, charge_id, endereco_btc, endereco_usdt, endereco_eth, endereco_entrega, moeda_pagamento, codigo_pedido) VALUES (?, 'pendente', ?, ?, ?, ?, ?, 'BTC/USDT/ETH', ?)",
                  (total, charge_id, ENDERECO_BTC, ENDERECO_USDT, ENDERECO_ETH, morada, codigo))
        conn.commit()
        conn.close()
        session['codigo_pedido'] = codigo
        session.pop('carrinho', None)  # limpa carrinho
        return render_template_string(PAGAMENTO_HTML, total=total, codigo=codigo)
    return render_template_string(CHECKOUT_HTML)

@app.route('/pagar/<cripto>')
def pagar(cripto):
    codigo = session.get('codigo_pedido')
    if not codigo:
        return redirect(url_for('index'))
    endereco = ENDERECO_BTC if cripto == 'btc' else (ENDERECO_USDT if cripto == 'usdt' else ENDERECO_ETH)
    return render_template_string(PAGAMENTO_CRIPTO_HTML, cripto=cripto.upper(), endereco=endereco, codigo=codigo)

@app.route('/solicitar_entrega', methods=['POST'])
def solicitar_entrega():
    codigo = request.form.get('codigo')
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id, total_chf, endereco_entrega, codigo_pedido, cripto_selecionada FROM pedidos WHERE codigo_pedido=?", (codigo,))
    pedido = c.fetchone()
    conn.close()
    if not pedido:
        return "Pedido não encontrado", 404
    pedido_id, total, morada, codigo, cripto = pedido
    agora = time.strftime('%Y-%m-%d %H:%M:%S')
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE pedidos SET status='aguardando_confirmacao', hora_solicitacao_entrega=? WHERE id=?", (agora, pedido_id))
    conn.commit()
    conn.close()
    msg_admin = f"🚨 *New delivery request*\n\nCode: {codigo}\nAmount: CHF {total:.2f}\nAddress: {morada}\nSelected crypto: {cripto if cripto else 'Not informed'}\nRequest date/time: {agora}"
    teclado = {'inline_keyboard': [
        [{'text': '✅ Confirm payment', 'callback_data': f'confirmar_{pedido_id}'}],
        [{'text': '❌ Reject', 'callback_data': f'rejeitar_{pedido_id}'}]
    ]}
    enviar_mensagem(CHAT_ID_NOTIFICACOES, msg_admin, reply_markup=teclado, parse_mode='Markdown')
    return "Pedido enviado! O admin irá confirmar."

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
