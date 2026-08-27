#!/bin/bash

# Inicia a aplicação Flask em segundo plano
python app.py &
APP_PID=$!
echo "Flask iniciado com PID $APP_PID"

# Aguarda 3 segundos para garantir que o servidor está pronto
sleep 3

# Inicia o túnel Cloudflared
cloudflared tunnel --url http://localhost:5000
