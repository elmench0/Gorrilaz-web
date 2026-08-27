import sqlite3
import json
import time
import random
import string
import os
import requests
from werkzeug.utils import secure_filename
from flask import Flask, render_template_string, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = 'chave-secreta-aleatoria'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Configurações
ADMIN_USER = 'admin'
ADMIN_PASSWORD = 'gorrilaz2024'   # Altere esta senha!

ENDERECO_BTC = 'bc1qe0ywvc6lq768ejcg7hp4rf2v9j8qd08w9xsu3g'
ENDERECO_USDT = '0x44cab4df7F829C75C4CC5237B92FF08170c69bDC'
ENDERECO_ETH = '0x44cab4df7F829C75C4CC5237B92FF08170c69bDC'
DISCORD_WEBHOOK_URL = 'https://discord.com/api/webhooks/1542613822433529917/CLd6jzlcbJAQEpnpD7r-Nv_Nbs0Ms311nSMyqnWzuMG7PgLoSoV8Z-quMmwksfprSA5t'

DB_NAME = '/data/data/com.termux/files/home/gorrila_bot/loja.db'

# ---------- Banco de dados ----------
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

def get_pedidos(status=None):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    if status:
        c.execute("SELECT id, total_chf, status, endereco_entrega, codigo_pedido, hora_solicitacao_entrega, cripto_selecionada, data_criacao FROM pedidos WHERE status=? ORDER BY id DESC", (status,))
    else:
        c.execute("SELECT id, total_chf, status, endereco_entrega, codigo_pedido, hora_solicitacao_entrega, cripto_selecionada, data_criacao FROM pedidos ORDER BY id DESC")
    pedidos = []
    for row in c.fetchall():
        pedidos.append({
            'id': row[0],
            'total': row[1],
            'status': row[2],
            'morada': row[3] if row[3] else '',
            'codigo': row[4] if row[4] else '',
            'hora_entrega': row[5] if row[5] else '',
            'cripto': row[6] if row[6] else '',
            'data': row[7]
        })
    conn.close()
    return pedidos

def atualizar_status_pedido(pedido_id, status):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE pedidos SET status=? WHERE id=?", (status, pedido_id))
    conn.commit()
    conn.close()

def enviar_notificacao_discord(texto):
    if not DISCORD_WEBHOOK_URL or DISCORD_WEBHOOK_URL.startswith('COLE_'):
        print("⚠️ Webhook do Discord não configurado.")
        return
    data = {"content": texto}
    try:
        resp = requests.post(DISCORD_WEBHOOK_URL, json=data, timeout=10)
        print(f"Notificação Discord: {resp.status_code}")
    except Exception as e:
        print(f"Erro ao enviar Discord: {e}")

# ---------- Templates ----------
BASE_HTML = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gorrilaz Terpz</title>
    <style>
        :root {
            --cor-fundo: #f5f5f5;
            --cor-card: #ffffff;
            --cor-botao: #1e7b3c;
            --cor-texto: #222;
            --cor-link: #1e7b3c;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--cor-fundo);
            color: var(--cor-texto);
            padding: 15px;
            min-height: 100vh;
        }
        .container {
            max-width: 500px;
            margin: 0 auto;
        }
        h1 { font-size: 1.5rem; margin-bottom: 15px; }
        h2 { font-size: 1.2rem; margin: 15px 0; }
        .card {
            background: var(--cor-card);
            border-radius: 12px;
            padding: 15px;
            margin-bottom: 15px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.05);
        }
        .btn {
            display: block;
            width: 100%;
            background: var(--cor-botao);
            color: white;
            padding: 12px;
            border-radius: 8px;
            text-decoration: none;
            text-align: center;
            font-weight: bold;
            margin: 8px 0;
            border: none;
            cursor: pointer;
            font-size: 1rem;
        }
        .btn:hover { opacity: 0.9; }
        .btn-small {
            display: inline-block;
            width: auto;
            padding: 8px 12px;
            font-size: 0.9rem;
            margin: 3px;
        }
        .product-img {
            width: 100%;
            height: 160px;
            object-fit: cover;
            border-radius: 8px;
            margin-bottom: 8px;
        }
        .grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }
        @media (min-width: 500px) {
            .grid { grid-template-columns: repeat(3, 1fr); }
        }
        label { display: block; margin-bottom: 5px; font-weight: 500; }
        input[type="text"], input[type="password"], textarea {
            width: 100%;
            padding: 10px;
            border: 1px solid #ccc;
            border-radius: 8px;
            font-size: 1rem;
            margin-bottom: 10px;
        }
        table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
        th, td { padding: 6px; text-align: left; border-bottom: 1px solid #ddd; }
        .status-badge {
            padding: 4px 8px;
            border-radius: 12px;
            font-size: 0.75rem;
            background: #eee;
            display: inline-block;
        }
        .status-pendente { background: #ffeeba; }
        .status-aguardando_confirmacao { background: #b8daff; }
        .status-pago { background: #c3e6cb; }
        .status-rejeitado { background: #f5c6cb; }
        .status-nao_recebido { background: #f5c6cb; }
        ul { list-style: none; padding: 0; }
        li { margin-bottom: 8px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🦍 Gorrilaz Terpz – 24H Delivery 🇨🇭</h1>
        <hr style="margin-bottom:15px;">
        {% block content %}{% endblock %}
    </div>
</body>
</html>
'''

INDEX_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>📂 Choose your vibe:</h2>
    <a href="/categoria/weed" class="btn">🌱 Top-Weeds</a>
    <a href="/categoria/hash" class="btn">⛽ Hash & Melts</a>
    <a href="/categoria/vapes" class="btn">💨 Vape & Puffs</a>
    <a href="/categoria/extracts" class="btn">🧪 Pure Extracts</a>
    <a href="/categoria/edibles" class="btn">🍬 Edibles</a>
    <a href="/carrinho" class="btn">🛒 My Cart</a>
    <a href="/track" class="btn">📦 Track Order</a>
''')

CATEGORIA_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>{{ categoria_nome }}</h2>
    <div class="grid">
        {% for p in produtos %}
        <a href="/produto/{{ p.id }}" style="text-decoration:none; color:inherit;">
            <div class="card" style="margin-bottom:0;">
                {% if p.midias %}
                    <img class="product-img" src="/static/uploads/{{ p.midias[0].file_id }}" alt="{{ p.nome }}">
                {% else %}
                    <div style="height:120px; background:#eee; border-radius:8px; display:flex; align-items:center; justify-content:center;">📷</div>
                {% endif %}
                <h3 style="font-size:1rem; margin-top:8px;">{{ p.nome }}</h3>
            </div>
        </a>
        {% endfor %}
    </div>
    <h3>Upload de foto para produto</h3>
    <form method="POST" action="/admin/upload_foto" enctype="multipart/form-data">
        <label>Produto:</label>
        <select name="produto_id" required>
            {% for p in produtos %}
            <option value="{{ p.id }}">{{ p.nome }}</option>
            {% endfor %}
        </select><br><br>
        <input type="file" name="foto" accept="image/*" required><br><br>
        <button type="submit" class="btn">Enviar foto</button>
    </form>
    <a href="/" class="btn">↩️ Go Back</a>
''')

PRODUTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>{{ produto.nome }}</h2>
    <div class="card">
        <form method="POST" action="/carrinho">
            <h3>Select an option:</h3>
            {% for opcao in opcoes %}
            <label style="display:flex; align-items:center; gap:8px; padding:8px; border:1px solid #ddd; border-radius:8px; margin-bottom:8px;">
                <input type="radio" name="opcao_id" value="{{ opcao.id }}" required>
                {{ opcao.nome }} - CHF {{ "%.2f"|format(opcao.preco_chf) }}
            </label>
            {% endfor %}
            <button type="submit" class="btn">Add to Cart</button>
        </form>
    </div>
    <a href="/categoria/{{ produto.categoria }}" class="btn">↩️ Go Back</a>
''')

CARRINHO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>🛒 Your Cart</h2>
    {% if itens %}
        <div class="card">
            {% for item in itens %}
            <div style="display:flex; justify-content:space-between; margin-bottom:8px;">
                <span>{{ item.qtd }}x {{ item.produto_nome }} ({{ item.opcao_nome }})</span>
                <span>CHF {{ "%.2f"|format(item.subtotal) }}</span>
            </div>
            {% endfor %}
            <hr>
            <div style="font-weight:bold; text-align:right;">Total: CHF {{ "%.2f"|format(total) }}</div>
        </div>
        <a href="/checkout" class="btn">🔒 Checkout</a>
    {% else %}
        <p>Your cart is empty.</p>
    {% endif %}
    <h3>Upload de foto para produto</h3>
    <form method="POST" action="/admin/upload_foto" enctype="multipart/form-data">
        <label>Produto:</label>
        <select name="produto_id" required>
            {% for p in produtos %}
            <option value="{{ p.id }}">{{ p.nome }}</option>
            {% endfor %}
        </select><br><br>
        <input type="file" name="foto" accept="image/*" required><br><br>
        <button type="submit" class="btn">Enviar foto</button>
    </form>
    <a href="/" class="btn">↩️ Go Back</a>
''')

CHECKOUT_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>📦 Checkout</h2>
    <div class="card">
        <form method="POST">
            <label>Full delivery address:</label>
            <textarea name="morada" rows="3" required></textarea><br><br>
            <button type="submit" class="btn">Continue to Payment</button>
        </form>
    </div>
''')

PAGAMENTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>💰 Payment</h2>
    <div class="card">
        <p><strong>Total:</strong> CHF {{ "%.2f"|format(total) }}</p>
        <p><strong>Order Code:</strong> {{ codigo }}</p>
        <p><a href="/track?codigo={{ codigo }}">Track this order</a></p>
        <h3>Choose cryptocurrency:</h3>
        <a href="/pagar/btc" class="btn">₿ Bitcoin (BTC)</a>
        <a href="/pagar/usdt" class="btn">💵 Tether (USDT)</a>
        <a href="/pagar/eth" class="btn">💎 Ethereum (ETH)</a>
    </div>
''')

PAGAMENTO_CRIPTO_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>Payment with {{ cripto }}</h2>
    <div class="card">
        <p>Send the amount to the address below:</p>
        <p><code style="word-break:break-all;">{{ endereco }}</code></p>
        <p>After paying, click below:</p>
        <form method="POST" action="/solicitar_entrega">
            <input type="hidden" name="codigo" value="{{ codigo }}">
            <button type="submit" class="btn">✅ I've paid / Request delivery</button>
        </form>
    </div>
''')

TRACK_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>📦 Track Your Order</h2>
    <form method="GET" action="/track">
        <input type="text" name="codigo" placeholder="Enter order code (e.g., GT01)" required>
        <button type="submit" class="btn">Check Status</button>
    </form>
    {% if pedido %}
    <div class="card">
        <p><strong>Code:</strong> {{ pedido.codigo }}</p>
        <p><strong>Total:</strong> CHF {{ "%.2f"|format(pedido.total) }}</p>
        <p><strong>Status:</strong> <span class="status-badge status-{{ pedido.status }}">{{ pedido.status }}</span></p>
        <p><strong>Address:</strong> {{ pedido.morada }}</p>
        <p><strong>Selected crypto:</strong> {{ pedido.cripto }}</p>
    </div>
    {% elif erro %}
    <p style="color:red;">Order not found. Please check the code.</p>
    {% endif %}
    <h3>Upload de foto para produto</h3>
    <form method="POST" action="/admin/upload_foto" enctype="multipart/form-data">
        <label>Produto:</label>
        <select name="produto_id" required>
            {% for p in produtos %}
            <option value="{{ p.id }}">{{ p.nome }}</option>
            {% endfor %}
        </select><br><br>
        <input type="file" name="foto" accept="image/*" required><br><br>
        <button type="submit" class="btn">Enviar foto</button>
    </form>
    <a href="/" class="btn">↩️ Go Back</a>
''')

ADMIN_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>🔧 Admin Panel</h2>
    <table>
        <tr><th>ID</th><th>Code</th><th>Total</th><th>Status</th><th>Action</th></tr>
        {% for p in pedidos %}
        <tr>
            <td>{{ p.id }}</td>
            <td>{{ p.codigo }}</td>
            <td>CHF {{ "%.2f"|format(p.total) }}</td>
            <td><span class="status-badge status-{{ p.status }}">{{ p.status }}</span></td>
            <td>
                {% if p.status == 'aguardando_confirmacao' %}
                <a href="/admin/confirmar/{{ p.id }}" class="btn btn-small">✅</a>
                <a href="/admin/rejeitar/{{ p.id }}" class="btn btn-small">❌</a>
                <a href="/admin/naorecebido/{{ p.id }}" class="btn btn-small">⚠️</a>
                {% else %}
                -
                {% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
    <h3>Upload de foto para produto</h3>
    <form method="POST" action="/admin/upload_foto" enctype="multipart/form-data">
        <label>Produto:</label>
        <select name="produto_id" required>
            {% for p in produtos %}
            <option value="{{ p.id }}">{{ p.nome }}</option>
            {% endfor %}
        </select><br><br>
        <input type="file" name="foto" accept="image/*" required><br><br>
        <button type="submit" class="btn">Enviar foto</button>
    </form>
    <a href="/" class="btn">↩️ Go Back</a>
''')

LOGIN_HTML = BASE_HTML.replace('{% block content %}{% endblock %}', '''
    <h2>Admin Login</h2>
    <form method="POST" action="/admin/login">
        <input type="text" name="usuario" placeholder="User" required>
        <input type="password" name="senha" placeholder="Password" required>
        <button type="submit" class="btn">Login</button>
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
    return render_template_string(CATEGORIA_HTML, categoria_nome=nomes.get(categoria, categoria), produtos=produtos, api_token='')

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
        session.pop('carrinho', None)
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
    atualizar_status_pedido(pedido_id, 'aguardando_confirmacao')

    base_url = request.host_url.rstrip('/')
    link_confirmar = f"{base_url}/admin/confirmar/{pedido_id}"
    link_rejeitar = f"{base_url}/admin/rejeitar/{pedido_id}"
    link_nao_recebido = f"{base_url}/admin/naorecebido/{pedido_id}"

    msg = (
        f"🚨 *New delivery request*\n\n"
        f"Code: {codigo}\n"
        f"Amount: CHF {total:.2f}\n"
        f"Address: {morada}\n"
        f"Selected crypto: {cripto if cripto else 'Not informed'}\n"
        f"Request date/time: {agora}\n\n"
        f"[✅ Confirmar]({link_confirmar})  |  [❌ Rejeitar]({link_rejeitar})  |  [⚠️ Não recebido]({link_nao_recebido})"
    )
    enviar_notificacao_discord(msg)

    return f"Pedido enviado! O admin irá confirmar. <br><a href='/track?codigo={codigo}'>Track your order</a>"

@app.route('/track')
def track_order():
    codigo_pedido = request.args.get('codigo')
    pedido = None
    erro = False
    if codigo_pedido:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, total_chf, status, endereco_entrega, codigo_pedido, cripto_selecionada FROM pedidos WHERE codigo_pedido=?", (codigo_pedido,))
        row = c.fetchone()
        conn.close()
        if row:
            pedido = {
                'id': row[0],
                'total': row[1],
                'status': row[2],
                'morada': row[3] if row[3] else '',
                'codigo': row[4],
                'cripto': row[5] if row[5] else ''
            }
        else:
            erro = True
    return render_template_string(TRACK_HTML, pedido=pedido, erro=erro)

# Admin
@app.route('/admin/upload_foto', methods=['POST'])
def upload_foto():
    if not session.get('admin_logged'):
        return redirect(url_for('admin'))
    produto_id = request.form.get('produto_id')
    if not produto_id:
        return "Produto não informado", 400
    if 'foto' not in request.files:
        return "Nenhuma foto enviada", 400
    foto = request.files['foto']
    if foto.filename == '':
        return "Nome de arquivo inválido", 400
    # Gera nome seguro e salva
    filename = secure_filename(foto.filename)
    nome_unico = f"{int(time.time())}_{filename}"
    caminho = os.path.join(app.config['UPLOAD_FOLDER'], nome_unico)
    foto.save(caminho)
    # Insere na tabela midias
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    # Próxima ordem
    c.execute("SELECT MAX(ordem) FROM midias WHERE produto_id=?", (produto_id,))
    max_ordem = c.fetchone()[0]
    proxima_ordem = (max_ordem + 1) if max_ordem is not None else 0
    c.execute("INSERT INTO midias (produto_id, file_id, tipo, ordem) VALUES (?, ?, 'foto', ?)",
              (produto_id, nome_unico, proxima_ordem))
    conn.commit()
    conn.close()
    return redirect(url_for('admin'))

@app.route('/admin', methods=['GET'])
def admin():
    if not session.get('admin_logged'):
        return render_template_string(LOGIN_HTML)
    pedidos = get_pedidos()
    produtos = get_produtos()
    return render_template_string(ADMIN_HTML, pedidos=pedidos, produtos=produtos)

@app.route('/admin/login', methods=['POST'])
def admin_login():
    usuario = request.form.get('usuario')
    senha = request.form.get('senha')
    if usuario == ADMIN_USER and senha == ADMIN_PASSWORD:
        session['admin_logged'] = True
        return redirect(url_for('admin'))
    return "Login inválido", 401

@app.route('/admin/confirmar/<int:pedido_id>')
def admin_confirmar(pedido_id):
    if not session.get('admin_logged'):
        return redirect(url_for('admin'))
    atualizar_status_pedido(pedido_id, 'pago')
    return redirect(url_for('admin'))

@app.route('/admin/rejeitar/<int:pedido_id>')
def admin_rejeitar(pedido_id):
    if not session.get('admin_logged'):
        return redirect(url_for('admin'))
    atualizar_status_pedido(pedido_id, 'rejeitado')
    return redirect(url_for('admin'))

@app.route('/admin/naorecebido/<int:pedido_id>')
def admin_naorecebido(pedido_id):
    if not session.get('admin_logged'):
        return redirect(url_for('admin'))
    atualizar_status_pedido(pedido_id, 'nao_recebido')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
