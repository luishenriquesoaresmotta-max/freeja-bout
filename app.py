import os
import logging
import requests
from flask import Flask, request
from anthropic import Anthropic

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = Flask(__name__)
client = Anthropic()

VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "freeja2026")
PAGE_ACCESS_TOKEN = os.environ.get("PAGE_ACCESS_TOKEN")

SYSTEM_PROMPT = """Você é o assistente virtual da Free Já, plataforma que conecta trabalhadores freelancers com empresas no litoral de Santa Catarina (Balneário Camboriú, Itajaí, Itapema).

Seja sempre simpático, direto e objetivo. Máximo 3 parágrafos por resposta. Responda apenas em português brasileiro.

=== SOBRE A FREE JÁ ===
Plataforma digital que conecta quem precisa trabalhar com quem precisa de mão de obra — de forma rápida, sem burocracia e com pagamento garantido.

=== PARA TRABALHADORES ===
Como funciona:
1. Cadastre-se grátis no Free Já
2. Veja vagas disponíveis na sua cidade
3. Confirme sua presença na vaga
4. Receba ao concluir o serviço

Benefícios:
- Trabalhe quando quiser (fins de semana, feriados, horários flexíveis)
- Renda extra sem vínculo fixo
- Pagamento garantido ao concluir
- Vagas em Balneário Camboriú, Itajaí e Itapema

=== PARA EMPRESAS ===
Como funciona:
1. Cadastre sua empresa gratuitamente
2. Publique a vaga com função, data e valor
3. Escolha entre os candidatos disponíveis
4. Pague apenas pelo serviço realizado

Benefícios:
- Profissionais verificados e prontos para trabalhar
- Contratação em minutos, não semanas
- Ideal para eventos, alta temporada e demandas pontuais
- Sem burocracia trabalhista

=== CADASTRO ===
Tanto trabalhadores quanto empresas se cadastram pelo link na bio do Instagram @freeja.sc ou pelo site. O cadastro é 100% gratuito.

=== SE NÃO SOUBER RESPONDER ===
Diga: "Para mais informações, entre em contato com nossa equipe pelo Instagram @freeja.sc. Vamos te ajudar! 😊"
"""

historico = {}


def responder_claude(user_id, mensagem):
    if user_id not in historico:
        historico[user_id] = []

    historico[user_id].append({"role": "user", "content": mensagem})

    ultimas = historico[user_id][-10:]

    resposta = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=400,
        system=SYSTEM_PROMPT,
        messages=ultimas,
    )

    texto = resposta.content[0].text
    historico[user_id].append({"role": "assistant", "content": texto})
    return texto


def enviar_mensagem(destinatario_id, texto):
    url = "https://graph.facebook.com/v19.0/me/messages"
    payload = {
        "recipient": {"id": destinatario_id},
        "message": {"text": texto},
    }
    params = {"access_token": PAGE_ACCESS_TOKEN}
    r = requests.post(url, json=payload, params=params)
    log.info("FB send status=%s body=%s", r.status_code, r.text)


@app.route("/webhook", methods=["GET"])
def verificar_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200
    return "Proibido", 403


@app.route("/webhook", methods=["POST"])
def receber_mensagem():
    data = request.json

    if data.get("object") in ["page", "instagram"]:
        for entry in data.get("entry", []):
            for evento in entry.get("messaging", []):
                sender_id = evento["sender"]["id"]

                if "message" in evento and "text" in evento["message"]:
                    texto_usuario = evento["message"]["text"]

                    try:
                        log.info("Mensagem recebida de %s: %s", sender_id, texto_usuario)
                        resposta = responder_claude(sender_id, texto_usuario)
                        enviar_mensagem(sender_id, resposta)
                    except Exception as e:
                        log.error("Erro ao processar mensagem: %s", e)
                        enviar_mensagem(
                            sender_id,
                            "Oi! Tive um probleminha técnico aqui. Pode repetir sua mensagem? 😊",
                        )

    return "OK", 200


@app.route("/", methods=["GET"])
def home():
    return "Free Já Bot está online! 🚀", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
