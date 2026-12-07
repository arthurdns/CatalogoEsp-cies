import streamlit as st
import streamlit.components.v1 as components
import json
import os
import uuid
import re
import urllib.parse
import urllib.request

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


@st.cache_data(show_spinner=False)
def obter_coordenadas(local):
    """Converte coordenadas digitadas ou nomes de lugares em (latitude, longitude)."""
    if not local or not local.strip():
        return None

    texto = local.strip()

    # 1. Verifica se o usuário digitou latitude e longitude (ex: -9.3891, -40.5027)
    match_coord = re.match(
        r'^\s*([-+]?\d{1,2}(?:\.\d+)?)\s*[,;\s]\s*([-+]?\d{1,3}(?:\.\d+)?)\s*$',
        texto
    )
    if match_coord:
        lat = float(match_coord.group(1))
        lon = float(match_coord.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return (lat, lon)

    # 2. Caso seja nome de rio, cidade ou região, busca as coordenadas via OpenStreetMap (Nominatim)
    try:
        query = urllib.parse.quote(texto)
        url = f"https://nominatim.openstreetmap.org/search?q={query}&format=json&limit=1"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "CatalogoPeixesStreamlit/1.0"}
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            dados = json.loads(response.read().decode("utf-8"))
            if dados:
                return (float(dados[0]["lat"]), float(dados[0]["lon"]))
    except Exception:
        pass

    return None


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


def exibir_mapa_geral_especies(lista_peixes, altura=520):
    """Exibe um mapa com todos os peixes encontrados (ponto vermelho = risco, ponto verde = seguro)."""
    marcadores = []
    nao_localizados = []
    atualizou_cache = False

    for p in lista_peixes:
        local = p.get("local_encontrado", "").strip()
        if not local:
            continue

        lat = p.get("lat")
        lon = p.get("lon")
        if lat is None or lon is None:
            coords = obter_coordenadas(local)
            if coords:
                lat, lon = coords
                p["lat"] = lat
                p["lon"] = lon
                atualizou_cache = True

        if lat is not None and lon is not None:
            em_extincao = bool(p.get("em_extincao", False))
            maps_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(local)}"
            marcadores.append({
                "nome": p.get("nome_popular", "Sem nome"),
                "cientifico": p.get("nome_cientifico", ""),
                "habitat": p.get("habitat", "Não informado"),
                "local": local,
                "lat": lat,
                "lon": lon,
                "em_extincao": em_extincao,
                "maps_url": maps_url
            })
        else:
            nao_localizados.append(f"{p.get('nome_popular', 'Sem nome')} ({local})")

    if atualizou_cache:
        salvar_dados(lista_peixes)

    total_risco = sum(1 for m in marcadores if m["em_extincao"])
    total_seguro = len(marcadores) - total_risco

    col1, col2, col3 = st.columns(3)
    col1.metric("📍 Total no Mapa", len(marcadores))
    col2.metric("🔴 Em Risco de Extinção", total_risco)
    col3.metric("🟢 Fora de Risco", total_seguro)

    filtro_mapa = st.radio(
        "Exibir no mapa:",
        ["Todos", "Apenas em risco (🔴)", "Fora de risco (🟢)"],
        horizontal=True
    )

    if filtro_mapa == "Apenas em risco (🔴)":
        marcadores_exibir = [m for m in marcadores if m["em_extincao"]]
    elif filtro_mapa == "Fora de risco (🟢)":
        marcadores_exibir = [m for m in marcadores if not m["em_extincao"]]
    else:
        marcadores_exibir = marcadores

    st.markdown(
        "**Legenda:** &nbsp;&nbsp; 🔴 **Ponto Vermelho:** Espécie em risco de extinção "
        "&nbsp;&nbsp;|&nbsp;&nbsp; 🟢 **Ponto Verde:** Espécie fora de risco"
    )

    if not marcadores_exibir:
        st.info(
            "Nenhuma espécie com localização válida para exibir no filtro atual. "
            "Cadastre ou edite uma espécie informando o local (ex: 'Rio Amazonas, Manaus - AM' ou '-3.1190, -60.0217')."
        )
    else:
        marcadores_json = json.dumps(marcadores_exibir, ensure_ascii=False)
        mapa_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8" />
            <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
            <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
            <style>
                body {{ margin: 0; padding: 0; font-family: sans-serif; }}
                #map {{ width: 100%; height: {altura}px; border-radius: 10px; }}
                .popup-card h4 {{ margin: 0 0 4px 0; font-size: 15px; }}
                .popup-card p {{ margin: 3px 0; font-size: 13px; }}
                .badge-risco {{ color: #dc2626; font-weight: bold; }}
                .badge-seguro {{ color: #16a34a; font-weight: bold; }}
            </style>
        </head>
        <body>
            <div id="map"></div>
            <script>
                const dados = {marcadores_json};
                const map = L.map('map').setView([-14.235, -51.925], 4);

                L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
                    maxZoom: 18,
                    attribution: '&copy; OpenStreetMap'
                }}).addTo(map);

                const bounds = [];

                dados.forEach(item => {{
                    const cor = item.em_extincao ? '#dc2626' : '#16a34a';

                    const marcador = L.circleMarker([item.lat, item.lon], {{
                        radius: 10,
                        fillColor: cor,
                        color: '#ffffff',
                        weight: 2.5,
                        opacity: 1,
                        fillOpacity: 0.95
                    }}).addTo(map);

                    const statusHtml = item.em_extincao
                        ? '<span class="badge-risco">🚨 Em risco de extinção</span>'
                        : '<span class="badge-seguro">✅ Não está em extinção</span>';

                    const cientificoTxt = item.cientifico ? ` <i>(${{item.cientifico}})</i>` : '';

                    const popupHtml = `
                        <div class="popup-card">
                            <h4>🐟 ${{item.nome}}${{cientificoTxt}}</h4>
                            <p>${{statusHtml}}</p>
                            <p><b>Habitat:</b> ${{item.habitat || 'Não informado'}}</p>
                            <p><b>Local:</b> ${{item.local}}</p>
                            <p><a href="${{item.maps_url}}" target="_blank">🗺️ Abrir no Google Maps</a></p>
                        </div>
                    `;

                    marcador.bindPopup(popupHtml);
                    bounds.push([item.lat, item.lon]);
                }});

                if (bounds.length === 1) {{
                    map.setView(bounds[0], 10);
                }} else if (bounds.length > 1) {{
                    map.fitBounds(bounds, {{ padding: [45, 45] }});
                }}
            </script>
        </body>
        </html>
        """
        components.html(mapa_html, height=altura + 10)

    if nao_localizados:
        st.warning(
            "⚠️ Não foi possível obter coordenadas exatas para: "
            + ", ".join(nao_localizados)
            + ". Edite o registro informando cidade/estado ou latitude e longitude."
        )


def exibir_card_peixe(peixe, largura_img=400, altura_mapa=280):
    """Renderiza os detalhes completos de uma espécie."""
    titulo = (
        f"{peixe['nome_popular']} ({peixe['nome_cientifico']})"
        if peixe.get('nome_cientifico')
        else peixe['nome_popular']
    )
    st.subheader(titulo)

    if peixe.get("em_extincao", False):
        st.error("🚨 **Status:** Espécie em extinção")
    else:
        st.success("✅ **Status:** Não está em extinção")

    if peixe.get("imagem") and os.path.exists(peixe["imagem"]):
        st.image(peixe["imagem"], width=largura_img)
    elif peixe.get("imagem"):
        st.caption("⚠️ Imagem não encontrada no servidor.")

    st.write(
        f"**Habitat:** {peixe.get('habitat') or 'Não informado'} | "
        f"**Tamanho:** {peixe.get('tamanho') or 'Não informado'} | "
        f"**Peso:** {peixe.get('peso') or 'Não informado'}"
    )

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
    ["Listar Espécies", "mapa especies", "Pesquisar", "Cadastrar", "Alterar/Excluir"]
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

elif opcao == "mapa especies":
    st.header("🗺️ Mapa Geral de Espécies")
    if not st.session_state.peixes:
        st.info("Nenhuma espécie cadastrada no catálogo ainda.")
    else:
        exibir_mapa_geral_especies(st.session_state.peixes)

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
                local_limpo = local_encontrado.strip()
                coords = obter_coordenadas(local_limpo) if local_limpo else None

                novo = {
                    "nome_popular": nome.strip(),
                    "nome_cientifico": cientifico.strip(),
                    "habitat": habitat.strip(),
                    "tamanho": tamanho.strip(),
                    "peso": peso.strip(),
                    "em_extincao": em_extincao,
                    "local_encontrado": local_limpo,
                    "lat": coords[0] if coords else None,
                    "lon": coords[1] if coords else None,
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
                local_limpo = novo_local.strip()
                coords = obter_coordenadas(local_limpo) if local_limpo else None

                st.session_state.peixes[idx]['nome_popular'] = novo_nome.strip()
                st.session_state.peixes[idx]['nome_cientifico'] = novo_cientifico.strip()
                st.session_state.peixes[idx]['habitat'] = novo_habitat.strip()
                st.session_state.peixes[idx]['tamanho'] = novo_tamanho.strip()
                st.session_state.peixes[idx]['peso'] = novo_peso.strip()
                st.session_state.peixes[idx]['em_extincao'] = novo_em_extincao
                st.session_state.peixes[idx]['local_encontrado'] = local_limpo
                st.session_state.peixes[idx]['lat'] = coords[0] if coords else None
                st.session_state.peixes[idx]['lon'] = coords[1] if coords else None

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
