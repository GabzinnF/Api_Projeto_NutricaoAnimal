import random
from flask import Flask, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy import select
from models import (
    AlertaOcorrencias,
    Blocos,
    Galpoes,
    Insumos,
    Leituras,
    Sensores,
    Setores,
    Usuarios,
    db_session,
)

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = "batata"
jwt = JWTManager(app)


def sortear_valor_1_a_80():
    """Seleciona um número inteiro de 1 a 80 usando random."""
    return random.randint(1, 80)


@app.teardown_appcontext
def fechar_sessao(_exception=None):
    db_session.remove()


@app.route("/")
def home():
    return jsonify({"status": "API ativa"})


@app.route("/cadastro_usuario", methods=["POST"])
@app.route("/api/cadastro_usuario", methods=["POST"])
def cadastro_usuario():
    dados = request.get_json() or {}
    nome = str(dados.get("nome") or "").strip()
    email = str(dados.get("email") or "").strip()
    cpf = "".join(ch for ch in str(dados.get("cpf") or "") if ch.isdigit())
    senha = str(dados.get("senha") or "")

    if not nome or not email or not cpf or not senha:
        return jsonify({"msg": "Preencha todos os campos"}), 400

    if len(cpf) != 11:
        return jsonify({"msg": "CPF deve ter 11 números"}), 400

    try:
        existe_email = db_session.execute(
            select(Usuarios).where(Usuarios.email == email)
        ).scalar_one_or_none()
        if existe_email:
            return jsonify({"msg": "E-mail já cadastrado"}), 409

        existe_cpf = db_session.execute(
            select(Usuarios).where(Usuarios.cpf == cpf)
        ).scalar_one_or_none()
        if existe_cpf:
            return jsonify({"msg": "CPF já cadastrado"}), 409

        usuario = Usuarios(nome=nome, email=email, cpf=cpf)
        usuario.set_password(senha)
        db_session.add(usuario)
        db_session.commit()

        return jsonify({
            "msg": "Usuário cadastrado com sucesso",
            "usuario": usuario.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/login", methods=["POST"])
def login():
    dados = request.get_json() or {}
    email = str(dados.get("email") or "").strip()
    senha = str(dados.get("senha") or "")

    if not email or not senha:
        return jsonify({"msg": "Preencha todos os campos"}), 400

    usuario = db_session.execute(
        select(Usuarios).where(Usuarios.email == email)
    ).scalar_one_or_none()

    if usuario and usuario.check_password_hash(senha):
        token = create_access_token(
            identity=str(usuario.id_usuario),
            additional_claims={"nome": usuario.nome, "email": usuario.email},
        )
        return jsonify({
            "msg": "Login realizado com sucesso",
            "access_token": token,
            "usuario": usuario.serialize(),
        }), 200

    return jsonify({"msg": "E-mail ou senha incorretos"}), 401


@app.route("/api/cadastrar_galpoes", methods=["POST"])
def criar_galpao():
    dados = request.get_json() or {}
    nome = str(dados.get("nome") or "").strip()
    descricao = str(dados.get("descricao") or "").strip()
    estatus = str(dados.get("estatus") or dados.get("status") or "Ativo").strip()

    if not nome or not descricao:
        return jsonify({"msg": "Preencha nome e descrição"}), 400
    if estatus not in ["Ativo", "Desativado"]:
        return jsonify({"msg": "Status inválido"}), 400

    try:
        galpao = Galpoes(nome=nome, descricao=descricao, status=estatus)
        db_session.add(galpao)
        db_session.commit()
        return jsonify({
            "msg": "Galpão cadastrado com sucesso",
            "galpao": galpao.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/editar_galpao/<int:id_galpao>", methods=["PUT"])
def editar_galpao(id_galpao):
    dados = request.get_json() or {}
    estatus = str(dados.get("estatus") or dados.get("status") or "").strip()
    if estatus not in ["Ativo", "Desativado"]:
        return jsonify({"msg": "Status inválido"}), 400

    galpao = db_session.get(Galpoes, id_galpao)
    if not galpao:
        return jsonify({"msg": "Galpão não encontrado"}), 404

    galpao.status = estatus
    db_session.commit()
    return jsonify({"msg": "Status atualizado", "galpao": galpao.serialize()}), 200


@app.route("/api/cadastrar_blocos", methods=["POST"])
def criar_bloco():
    dados = request.get_json() or {}
    nome = str(dados.get("nome") or "").strip()
    id_galpao_raw = dados.get("id_galpao")

    if not nome or id_galpao_raw in [None, ""]:
        return jsonify({"msg": "Preencha todos os campos"}), 400

    try:
        id_galpao = int(str(id_galpao_raw))
        if not db_session.get(Galpoes, id_galpao):
            return jsonify({"msg": "Galpão não encontrado"}), 404

        bloco = Blocos(nome=nome, id_galpao=id_galpao)
        db_session.add(bloco)
        db_session.commit()
        return jsonify({
            "msg": "Bloco cadastrado com sucesso",
            "bloco": bloco.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/cadastrar_insumos", methods=["POST"])
def criar_insumo():
    dados = request.get_json() or {}
    campos = [
        "nome",
        "tipo",
        "umidade_max",
        "umidade_min",
        "temperatura_max",
        "temperatura_min",
        "quantidade",
        "unidade_medida",
    ]
    if any(dados.get(campo) in [None, ""] for campo in campos):
        return jsonify({"msg": "Preencha todos os campos"}), 400

    try:
        quantidade = float(str(dados.get("quantidade")))
        if quantidade < 0:
            return jsonify({"msg": "A quantidade não pode ser negativa"}), 400

        insumo = Insumos(
            nome=str(dados.get("nome") or "").strip(),
            tipo=str(dados.get("tipo") or "").strip(),
            umidade_max=str(dados.get("umidade_max") or ""),
            umidade_min=str(dados.get("umidade_min") or ""),
            umidade_atual="0",
            temperatura_max=str(dados.get("temperatura_max") or ""),
            temperatura_min=str(dados.get("temperatura_min") or ""),
            temperatura_atual="0",
            quantidade=quantidade,
            unidade_medida=str(dados.get("unidade_medida") or "").strip(),
        )
        db_session.add(insumo)
        db_session.commit()
        return jsonify({
            "msg": "Insumo cadastrado com sucesso",
            "insumo": insumo.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/cadastrar_setores", methods=["POST"])
def criar_setor():
    dados = request.get_json() or {}
    nome = str(dados.get("nome") or "").strip()
    id_insumo_raw = dados.get("id_insumo")
    id_bloco_raw = dados.get("id_bloco")
    capacidade_raw = dados.get("capacidade")
    if capacidade_raw in [None, ""]:
        capacidade_raw = dados.get("capacitade")
    quantidade_atual_raw = dados.get("quantidade_atual", 0)
    if quantidade_atual_raw in [None, ""]:
        quantidade_atual_raw = 0

    if not nome or id_insumo_raw in [None, ""] or id_bloco_raw in [None, ""] or capacidade_raw in [None, ""]:
        return jsonify({"msg": "Preencha todos os campos"}), 400

    try:
        id_insumo = int(str(id_insumo_raw))
        id_bloco = int(str(id_bloco_raw))
        capacidade_val = float(str(capacidade_raw))
        quantidade_atual = float(str(quantidade_atual_raw))

        if capacidade_val <= 0 or quantidade_atual < 0:
            return jsonify({"msg": "Quantidade ou capacidade inválida"}), 400
        if quantidade_atual > capacidade_val:
            return jsonify({"msg": "Quantidade maior que a capacidade do setor"}), 400

        insumo = db_session.get(Insumos, id_insumo)
        bloco = db_session.get(Blocos, id_bloco)
        if not insumo:
            return jsonify({"msg": "Insumo não encontrado"}), 404
        if not bloco:
            return jsonify({"msg": "Bloco não encontrado"}), 404

        setores_existentes = db_session.execute(
            select(Setores).where(Setores.id_insumo == id_insumo)
        ).scalars().all()
        ja_alocado = sum(float(s.quantidade_atual or 0) for s in setores_existentes)

        if ja_alocado + quantidade_atual > float(insumo.quantidade or 0):
            return jsonify({"msg": "Estoque insuficiente do insumo"}), 400

        setor = Setores(
            nome=nome,
            id_insumo=id_insumo,
            id_bloco=id_bloco,
            capacidade=capacidade_val,
            quantidade_atual=quantidade_atual,
        )
        db_session.add(setor)
        db_session.commit()
        return jsonify({
            "msg": "Setor cadastrado com sucesso",
            "setor": setor.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/cadastrar_sensores", methods=["POST"])
def criar_sensor():
    dados = request.get_json() or {}
    id_setor_raw = dados.get("id_setor")
    if id_setor_raw in [None, ""]:
        return jsonify({"msg": "Informe o setor"}), 400

    try:
        id_setor = int(str(id_setor_raw))
        setor = db_session.get(Setores, id_setor)
        if not setor:
            return jsonify({"msg": "Setor não encontrado"}), 404

        sensor_existente = db_session.execute(
            select(Sensores).where(Sensores.id_setor == id_setor)
        ).scalar_one_or_none()
        if sensor_existente:
            return jsonify({"msg": "Esse setor já possui um sensor"}), 409

        sensor = Sensores(id_setor=id_setor)
        db_session.add(sensor)
        db_session.commit()
        return jsonify({
            "msg": "Sensor cadastrado com sucesso",
            "sensor": sensor.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


def verificar_alerta(leitura, insumo):
    valor = float(leitura.valor_leitura or 0)

    if leitura.tipo_leitura == "temperatura":
        limite_max = float(insumo.temperatura_max or 0)
        tipo = 1
    else:
        limite_max = float(insumo.umidade_max or 0)
        tipo = 2

    if valor < limite_max:
        status_alerta = "Normal"
    else:
        status_alerta = "Alerta"

    alerta_existente = db_session.execute(
        select(AlertaOcorrencias).where(AlertaOcorrencias.id_leitura == leitura.id_leitura)
    ).scalar_one_or_none()

    if not alerta_existente:
        alerta = AlertaOcorrencias(
            id_leitura=leitura.id_leitura,
            valor_registrado=leitura.valor_leitura,
            tipo_alerta=tipo,
            status_=status_alerta,
        )
        db_session.add(alerta)
    return status_alerta


@app.route("/api/cadastrar_leituras", methods=["POST"])
def criar_leitura():
    dados = request.get_json() or {}
    id_sensor_raw = dados.get("id_sensor")
    temp_raw = dados.get("valor_leitura_temperatura")
    umid_raw = dados.get("valor_leitura_umidade")

    if id_sensor_raw in [None, ""]:
        return jsonify({"msg": "Informe o sensor"}), 400

    try:
        id_sensor = int(str(id_sensor_raw))
        sensor = db_session.get(Sensores, id_sensor)
        if not sensor:
            return jsonify({"msg": "Sensor não encontrado"}), 404

        setor = db_session.get(Setores, sensor.id_setor)
        if not setor:
            return jsonify({"msg": "Setor não encontrado"}), 404

        if float(setor.quantidade_atual or 0) <= 0:
            return jsonify({"msg": "Sensor inativo. O setor está vazio."}), 400

        insumo = db_session.get(Insumos, setor.id_insumo)
        if not insumo:
            return jsonify({"msg": "Insumo não encontrado"}), 404

        temperatura = (
            float(str(temp_raw))
            if temp_raw not in [None, ""]
            else float(sortear_valor_1_a_80())
        )
        umidade = (
            float(str(umid_raw))
            if umid_raw not in [None, ""]
            else float(sortear_valor_1_a_80())
        )

        leitura_temp = Leituras(
            id_sensor=id_sensor,
            valor_leitura=temperatura,
            tipo_leitura="temperatura",
        )
        db_session.add(leitura_temp)
        db_session.flush()
        status_temp = verificar_alerta(leitura_temp, insumo)

        leitura_umid = Leituras(
            id_sensor=id_sensor,
            valor_leitura=umidade,
            tipo_leitura="umidade",
        )
        db_session.add(leitura_umid)
        db_session.flush()
        status_umid = verificar_alerta(leitura_umid, insumo)

        insumo.temperatura_atual = str(temperatura)
        insumo.umidade_atual = str(umidade)
        db_session.commit()

        return jsonify({
            "msg": "Leituras cadastradas com sucesso",
            "status_temperatura": status_temp,
            "status_umidade": status_umid,
            "temperatura": leitura_temp.serialize(),
            "umidade": leitura_umid.serialize(),
        }), 201
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_galpoes")
def listar_galpoes():
    try:
        itens = db_session.execute(select(Galpoes)).scalars().all()
        return jsonify({"Galpoes": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_blocos")
def listar_blocos():
    try:
        itens = db_session.execute(select(Blocos)).scalars().all()
        return jsonify({"Blocos": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_setores")
def listar_setores():
    try:
        itens = db_session.execute(select(Setores)).scalars().all()
        return jsonify({"Setores": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_insumos")
def listar_insumos():
    try:
        itens = db_session.execute(select(Insumos)).scalars().all()
        return jsonify({"Insumos": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_sensores")
def listar_sensores():
    try:
        itens = db_session.execute(select(Sensores)).scalars().all()
        return jsonify({"Sensores": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todas_leituras")
def listar_leituras():
    try:
        itens = db_session.execute(select(Leituras)).scalars().all()
        return jsonify({"Leitura": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_usuarios")
def listar_usuarios():
    try:
        itens = db_session.execute(select(Usuarios)).scalars().all()
        return jsonify({"Usuario": [item.serialize() for item in itens]}), 200
    except Exception as erro:
        return jsonify({"msg": str(erro)}), 500


@app.route("/todos_alertas")
def listar_alertas():
    try:
        resultado = db_session.execute(select(AlertaOcorrencias)).scalars().all()
        lista_alertas = []

        for alerta in resultado:
            dados = alerta.serialize()
            nome_setor = "Não identificado"
            nome_bloco = "Não identificado"
            nome_galpao = "Não identificado"
            tipo_leitura = "Não identificado"
            limite_max = None

            leitura = db_session.get(Leituras, alerta.id_leitura)
            if leitura is not None:
                tipo_leitura = str(leitura.tipo_leitura or "Não identificado")
                sensor = db_session.get(Sensores, leitura.id_sensor)
                if sensor is not None:
                    setor = db_session.get(Setores, sensor.id_setor)
                    if setor is not None:
                        nome_setor = str(setor.nome or "Não identificado")
                        bloco = db_session.get(Blocos, setor.id_bloco)
                        if bloco is not None:
                            nome_bloco = str(bloco.nome or "Não identificado")
                            galpao = db_session.get(Galpoes, bloco.id_galpao)
                            if galpao is not None:
                                nome_galpao = str(galpao.nome or "Não identificado")
                        insumo = db_session.get(Insumos, setor.id_insumo)
                        if insumo is not None:
                            valor_num = float(leitura.valor_leitura or 0)
                            if tipo_leitura == "temperatura":
                                limite_max = insumo.temperatura_max
                                max_num = float(insumo.temperatura_max or 0)
                            else:
                                limite_max = insumo.umidade_max
                                max_num = float(insumo.umidade_max or 0)

                            status_calculado = "Normal" if valor_num < max_num else "Alerta"
                            dados["status_"] = status_calculado
                            dados["status"] = status_calculado

            dados["nome_setor"] = nome_setor
            dados["nome_bloco"] = nome_bloco
            dados["nome_galpao"] = nome_galpao
            dados["tipo_leitura"] = tipo_leitura
            dados["limite_max"] = limite_max
            dados["temperatura_max"] = limite_max
            lista_alertas.append(dados)

        return jsonify({"Alerta": lista_alertas}), 200
    except Exception as erro:
        db_session.rollback()
        return jsonify({"msg": str(erro)}), 500


@app.route("/api/dados_protegidos")
@jwt_required()
def protegido():
    return jsonify({
        "msg": "Acesso autorizado",
        "usuario": get_jwt_identity(),
    }), 200


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)