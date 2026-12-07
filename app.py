import streamlit as st
import streamlit.components.v1 as components
import json
import os
import uuid
import urllib.parse

ARQUIVO_DADOS = 'dados_peixes.json'
PASTA_IMAGENS = 'imagens'

# Garante que a pasta 'imagens' exista
os.makedirs(PASTA_IMAGENS, exist_ok=True)


def carregar_dados():
    if os.path.exists(ARQUIVO_DADOS):
        try:
            with open(ARQUIVO_DADOS, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []
    return []


def salvar_dados(dados):
    with open(ARQUIVO_DADOS, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=4)


def salvar_imagem_local(imagem_upload):
    """Salva a foto enviada pelo usuário com nome único na pasta local."""
    if imagem_upload is not None:
        extensao = imagem_upload.name.split('.')[-1].lower()
        nome_arquivo = f"{uuid.uuid4().hex}.{extensao}"
        caminho_completo = os.path.join(PASTA_IMAGENS, nome_arquivo)

        with open(caminho_completo, "wb") as f:
            f.write(imagem_upload.getbuffer())

        return caminho_completo.replace('\\', '/')
    return ""


def remover_imagem_local(caminho):
    """Remove a imagem antiga do servidor quando substituída ou excluída."""
    if caminho and os.path.exists(caminho):
        os.remove(caminho)


def exibir_mapa_google(local, altura=280):
    """Exibe o mapa incorporado do Google Maps e um botão para abrir externamente."""
    if local and local.strip():
        query = urllib.parse.quote(local.strip())
        embed_url = f"https://maps.google.com/maps?q={query}&t=&z=11&ie=UTF8&iwloc=&output=embed"
        maps_url = f"https://www.google.com/maps/search/?api=1&query={query}"

        st.write(f"**📍 Local encontrado:** {local}")
        iframe_html = f"""
        <iframe
            width="100%"
            height="{altura}"
            frameborder="0"
            style="border:0; border-radius: 8px;"
            src="{embed_url}"
            allowfullscreen>
        </iframe>
        """
        components.html(iframe_html, height=altura + 10)
        st.link_button("🗺️ Abrir no Google Maps", maps_url)


def exibir_card_peixe(peixe, largura_img=400, altura_mapa=280):
    """Renderiza os detalhes completos de uma espécie."""
    titulo = (
        f"{peixe['nome_popular']} ({peixe['nome_cientifico']})"
        if peixe.get('nome_cientifico')
        else peixe['nome_popular']
    )
    st.subheader(titulo)

    # Indicador de extinção
    if peixe.get("em_extincao", False):
        st.error("🚨 **Status:** Espécie em extinção")
    else:
        st.success("✅ **Status:** Não está em extinção")

    # Imagem do peixe
    if peixe.get("imagem") and os.path.exists(peixe["imagem"]):
        st.image(peixe["imagem"], width=largura_img)
    elif peixe.get("imagem"):
        st.caption("⚠️ Imagem não encontrada no servidor.")

    # Informações gerais
    st.write(
        f"**Habitat:** {peixe.get('habitat') or 'Não informado'} | "
        f"**Tamanho:** {peixe.get('tamanho') or 'Não informado'} | "
        f"**Peso:** {peixe.get('peso') or 'Não informado'}"
    )

    # Mapa do Google Maps com o local onde foi encontrado
    local = peixe.get("local_encontrado", "")
    if local:
        exibir_mapa_google(local, altura=altura_mapa)
    else:
        st.caption("📍 Local de ocorrência não informado.")

    st.divider()


if 'peixes' not in st.session_state:
    st.session_state.peixes = carregar_dados()

st.title("🐟 Catálogo de Espécies de Peixes")
st.sidebar.title("Navegação")
opcao = st.sidebar.radio(
    "Escolha uma opção:",
    ["Listar Espécies", "Pesquisar", "Cadastrar", "Alterar/Excluir"]
)

if opcao == "Listar Espécies":
    st.header("Catálogo Completo")
    if not st.session_state.peixes:
        st.info("Nenhuma espécie cadastrada no catálogo ainda.")
    else:
        filtro_extincao = st.selectbox(
            "Filtrar por status de conservação:",
            ["Todos", "Apenas em extinção", "Não ameaçados"]
        )

        peixes_filtrados = st.session_state.peixes
        if filtro_extincao == "Apenas em extinção":
            peixes_filtrados = [p for p in peixes_filtrados if p.get("em_extincao", False)]
        elif filtro_extincao == "Não ameaçados":
            peixes_filtrados = [p for p in peixes_filtrados if not p.get("em_extincao", False)]

        if not peixes_filtrados:
            st.warning("Nenhuma espécie encontrada para este filtro.")
        else:
            for peixe in peixes_filtrados:
                exibir_card_peixe(peixe)

elif opcao == "Pesquisar":
    st.header("Buscar no Banco de Dados")
    busca = st.text_input("Digite o nome popular, científico ou local encontrado:")
    if busca:
        termo = busca.strip().lower()
        resultados = [
            p for p in st.session_state.peixes
            if termo in p.get('nome_popular', '').lower()
            or termo in p.get('nome_cientifico', '').lower()
            or termo in p.get('local_encontrado', '').lower()
        ]
        if resultados:
            for peixe in resultados:
                exibir_card_peixe(peixe, largura_img=320, altura_mapa=250)
        else:
            st.warning("Espécie não encontrada.")

elif opcao == "Cadastrar":
    st.header("Cadastrar Nova Espécie")

    with st.form("form_cadastro", clear_on_submit=True):
        nome = st.text_input("Nome Popular *")
        cientifico = st.text_input("Nome Científico")
        habitat = st.text_input("Habitat (ex: Água doce, Marinho)")
        tamanho = st.text_input("Tamanho Estimado")
        peso = st.text_input("Peso Médio")
        em_extincao = st.checkbox("🚨 Esta espécie está em extinção?")
        local_encontrado = st.text_input(
            "Local onde foi encontrado (ex: Rio São Francisco, Petrolina - PE ou coordenadas -9.38, -40.50)"
        )
        imagem_upload = st.file_uploader(
            "Envie a foto do peixe (Arraste ou Clique)",
            type=["png", "jpg", "jpeg"]
        )

        enviado = st.form_submit_button("Salvar Espécie")

        if enviado:
            if nome.strip():
                caminho_imagem = salvar_imagem_local(imagem_upload)
                novo = {
                    "nome_popular": nome.strip(),
                    "nome_cientifico": cientifico.strip(),
                    "habitat": habitat.strip(),
                    "tamanho": tamanho.strip(),
                    "peso": peso.strip(),
                    "em_extincao": em_extincao,
                    "local_encontrado": local_encontrado.strip(),
                    "imagem": caminho_imagem
                }
                st.session_state.peixes.append(novo)
                salvar_dados(st.session_state.peixes)
                st.success(f"{nome.strip()} cadastrado com sucesso!")
            else:
                st.error("O Nome Popular é obrigatório para cadastrar!")

elif opcao == "Alterar/Excluir":
    st.header("Gerenciar Catálogo")

    if st.session_state.peixes:
        indices = list(range(len(st.session_state.peixes)))
        idx = st.selectbox(
            "Selecione a espécie para editar ou apagar:",
            indices,
            format_func=lambda i: (
                f"{st.session_state.peixes[i]['nome_popular']} "
                f"({st.session_state.peixes[i]['nome_cientifico'] or 'Sem nome científico'})"
            )
        )
        peixe_atual = st.session_state.peixes[idx]

        novo_nome = st.text_input("Nome Popular *", peixe_atual.get('nome_popular', ''), key=f"nome_{idx}")
        novo_cientifico = st.text_input("Nome Científico", peixe_atual.get('nome_cientifico', ''), key=f"cient_{idx}")
        novo_habitat = st.text_input("Habitat", peixe_atual.get('habitat', ''), key=f"hab_{idx}")
        novo_tamanho = st.text_input("Tamanho Estimado", peixe_atual.get('tamanho', ''), key=f"tam_{idx}")
        novo_peso = st.text_input("Peso Médio", peixe_atual.get('peso', ''), key=f"peso_{idx}")
        novo_em_extincao = st.checkbox(
            "🚨 Esta espécie está em extinção?",
            value=peixe_atual.get('em_extincao', False),
            key=f"ext_{idx}"
        )
        novo_local = st.text_input(
            "Local onde foi encontrado",
            peixe_atual.get('local_encontrado', ''),
            key=f"local_{idx}"
        )

        if novo_local.strip():
            exibir_mapa_google(novo_local, altura=220)

        st.write("---")
        st.write("**Imagem Atual:**")
        tem_imagem = bool(peixe_atual.get("imagem") and os.path.exists(peixe_atual["imagem"]))
        if tem_imagem:
            st.image(peixe_atual["imagem"], width=200)
            remover_foto = st.checkbox("Remover foto atual", key=f"rem_foto_{idx}")
        else:
            st.caption("Sem imagem cadastrada.")
            remover_foto = False

        nova_imagem_upload = st.file_uploader(
            "Substituir foto (deixe vazio para manter a atual)",
            type=["png", "jpg", "jpeg"],
            key=f"up_{idx}"
        )

        if nova_imagem_upload is not None:
            st.image(nova_imagem_upload, width=200, caption="Pré-visualização da NOVA imagem")

        col1, col2 = st.columns(2)
        if col1.button("Atualizar Espécie", key=f"btn_att_{idx}"):
            if not novo_nome.strip():
                st.error("O Nome Popular não pode ficar vazio!")
            else:
                st.session_state.peixes[idx]['nome_popular'] = novo_nome.strip()
                st.session_state.peixes[idx]['nome_cientifico'] = novo_cientifico.strip()
                st.session_state.peixes[idx]['habitat'] = novo_habitat.strip()
                st.session_state.peixes[idx]['tamanho'] = novo_tamanho.strip()
                st.session_state.peixes[idx]['peso'] = novo_peso.strip()
                st.session_state.peixes[idx]['em_extincao'] = novo_em_extincao
                st.session_state.peixes[idx]['local_encontrado'] = novo_local.strip()

                if nova_imagem_upload is not None:
                    remover_imagem_local(peixe_atual.get("imagem"))
                    st.session_state.peixes[idx]['imagem'] = salvar_imagem_local(nova_imagem_upload)
                elif remover_foto:
                    remover_imagem_local(peixe_atual.get("imagem"))
                    st.session_state.peixes[idx]['imagem'] = ""

                salvar_dados(st.session_state.peixes)
                st.success("Espécie atualizada com sucesso!")
                st.rerun()

        if col2.button("Excluir Espécie", key=f"btn_del_{idx}"):
            remover_imagem_local(peixe_atual.get("imagem"))
            st.session_state.peixes.pop(idx)
            salvar_dados(st.session_state.peixes)
            st.rerun()
    else:
        st.info("Nenhuma espécie cadastrada no momento.")
