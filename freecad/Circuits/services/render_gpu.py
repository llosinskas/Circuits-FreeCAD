"""Vista GPU (protótipo): desenho com o wgpu (Rust; DirectX 12 no Windows, Vulkan no Linux, Metal no Mac).

Os blocos de ``core.cena_gpu.montar`` ficam na memória da placa. Girar a vista só troca a matriz da
câmera; selecionar ou realçar só troca o estado do objeto. O objeto sob o cursor sai de uma imagem de
poucos pixels em que cada objeto é pintado com o número dele.
"""
import time

import numpy as np
import wgpu

from freecad.Circuits.core import cena_gpu as regras

AMOSTRAS = 4  # suavização das bordas
LADO_ALVO = 9  # px em volta do cursor
PROFUNDIDADE = "depth32float"
SELECIONADO, REALCADO, ESCONDIDO = 1, 2, 4  # escondido: só as linhas

WGSL = """
// frente.w: quanto a linha e o texto vêm para a frente da face (0 na folha, em que a ordem já é a altura);
// tela: largura, altura, pixels por unidade de espessura e a espessura mínima em pixels
struct Vista { mvp: mat4x4<f32>, frente: vec4<f32>, tela: vec4<f32>, mira: vec4<f32> };
@group(0) @binding(0) var<uniform> vista: Vista;
@group(0) @binding(1) var<storage, read> estado: array<u32>;
@group(1) @binding(0) var atlas: texture_2d<f32>;
@group(1) @binding(1) var filtro: sampler;

struct Saida {
    @builtin(position) pos: vec4<f32>,
    @location(0) cor: vec4<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(3) @interpolate(flat) ident: u32,
    @location(4) @interpolate(flat) traco: u32,
};

fn mirar(p: vec4<f32>) -> vec4<f32> {  // leva os pixels em volta do cursor para a imagem inteira
    return vec4<f32>((p.xy - vista.mira.xy) * vista.mira.zw, p.z, p.w);
}
fn pintar(cor: vec4<f32>, ident: u32) -> vec4<f32> {
    let e = estado[ident];
    if ((e & 1u) != 0u) { return vec4<f32>(0.11, 0.68, 0.11, cor.a); }
    if ((e & 2u) != 0u) { return vec4<f32>(0.88, 0.7, 0.1, cor.a); }
    return cor;
}

@vertex fn malha(@location(0) pos: vec3<f32>, @location(1) normal: vec3<f32>, @location(2) cor: vec4<f32>,
                 @location(3) ident: u32) -> Saida {
    var s: Saida;
    s.pos = mirar(vista.mvp * vec4<f32>(pos, 1.0));
    s.cor = pintar(cor, ident); s.normal = normal; s.ident = ident;
    return s;
}

@vertex fn linha(@builtin(vertex_index) k: u32, @location(0) p0: vec3<f32>, @location(1) p1: vec3<f32>,
                 @location(2) cor: vec4<f32>, @location(3) ident: u32, @location(4) largura: f32,
                 @location(5) traco: u32) -> Saida {
    let a = vista.mvp * vec4<f32>(p0, 1.0);
    let b = vista.mvp * vec4<f32>(p1, 1.0);
    let d = (b.xy - a.xy) * vista.tela.xy;
    let c = length(d);
    let eixo = select(vec2<f32>(1.0, 0.0), d / max(c, 1e-9), c > 1e-6);
    var pares = array<f32, 6>(-1.0, 1.0, -1.0, -1.0, 1.0, 1.0);
    let par = pares[k];
    let fim = k == 2u || k == 3u || k == 5u;
    let meia = max(largura * vista.tela.z, vista.tela.w) * 0.5;
    let p = select(a, b, fim);
    let ponta = select(-1.0, 1.0, fim);
    let desvio = (vec2<f32>(-eixo.y, eixo.x) * par + eixo * ponta) * meia * 2.0 / vista.tela.xy;
    var s: Saida;
    s.pos = mirar(vec4<f32>(p.xy + desvio, p.z - 0.00005 * vista.frente.w, 1.0));  // um pouco na frente da face dela
    s.cor = pintar(cor, ident); s.normal = vec3<f32>(0.0); s.ident = ident;
    if ((estado[ident] & 4u) != 0u) { s.pos = vec4<f32>(0.0, 0.0, 2.0, 1.0); }  // fora da imagem
    s.traco = traco; s.uv = vec2<f32>(select(0.0, c * 0.5, fim) / vista.tela.z, 0.0);  // px desde o começo
    return s;
}

@vertex fn letra(@builtin(vertex_index) k: u32, @location(0) pos: vec3<f32>, @location(1) lado: vec3<f32>,
                 @location(2) alto: vec3<f32>, @location(3) uv: vec4<f32>, @location(4) cor: vec4<f32>,
                 @location(5) ident: u32) -> Saida {
    var cantos = array<vec2<f32>, 6>(vec2(0.0, 0.0), vec2(1.0, 0.0), vec2(1.0, 1.0), vec2(0.0, 0.0), vec2(1.0, 1.0),
                                     vec2(0.0, 1.0));
    let c = cantos[k];
    var s: Saida;
    var p = vista.mvp * vec4<f32>(pos + lado * c.x + alto * c.y, 1.0);
    p.z -= 0.0001 * vista.frente.w;
    s.pos = mirar(p);
    s.uv = vec2<f32>(mix(uv.x, uv.z, c.x), mix(uv.w, uv.y, c.y));
    s.cor = pintar(cor, ident); s.normal = vec3<f32>(0.0); s.ident = ident;
    return s;
}

@fragment fn cor_da_face(s: Saida) -> @location(0) vec4<f32> {
    let n = length(s.normal);
    let luz = select(1.0, abs(dot(s.normal / max(n, 1e-9), vista.frente.xyz)), n > 1e-6);
    return vec4<f32>(s.cor.rgb * (0.35 + 0.65 * luz), s.cor.a);
}
@fragment fn cor_da_linha(s: Saida) -> @location(0) vec4<f32> {
    let x = s.uv.x;
    if (s.traco == 1u && x % 12.0 > 8.0) { discard; }
    if (s.traco == 2u && x % 6.0 > 3.0) { discard; }
    if (s.traco == 3u) { let k = x % 18.0; if (k > 10.0 && (k < 13.0 || k > 15.0)) { discard; } }
    return vec4<f32>(s.cor.rgb, 1.0);
}
@fragment fn cor_da_letra(s: Saida) -> @location(0) vec4<f32> {
    let a = textureSample(atlas, filtro, s.uv).r;
    if (a < 0.02) { discard; }
    return vec4<f32>(s.cor.rgb, a);
}
@fragment fn numero(s: Saida) -> @location(0) u32 { return s.ident; }
"""


def _atributos(tipo, formatos):
    return [{"format": f, "offset": tipo.fields[nome][1], "shader_location": i}
            for i, (nome, f) in enumerate(formatos)]


BLOCOS = {
    "malha": (regras.VERTICE, "vertex", [("pos", "float32x3"), ("normal", "float32x3"), ("cor", "unorm8x4"),
                                         ("ident", "uint32")]),
    "linha": (regras.LINHA, "instance", [("p0", "float32x3"), ("p1", "float32x3"), ("cor", "unorm8x4"),
                                         ("ident", "uint32"), ("largura", "float32"), ("traco", "uint32")]),
    "letra": (regras.TEXTO, "instance", [("pos", "float32x3"), ("lado", "float32x3"), ("alto", "float32x3"),
                                         ("uv", "float32x4"), ("cor", "unorm8x4"), ("ident", "uint32")]),
}
MISTURA = {"color": {"src_factor": "src-alpha", "dst_factor": "one-minus-src-alpha", "operation": "add"},
           "alpha": {"src_factor": "one", "dst_factor": "one-minus-src-alpha", "operation": "add"}}


class Desenhista:
    """Os blocos na placa de vídeo e as chamadas que os desenham."""

    def __init__(self, formato="bgra8unorm"):
        self.adaptador = wgpu.gpu.request_adapter_sync(power_preference="high-performance")
        if self.adaptador is None:
            raise RuntimeError("nenhuma placa de vídeo com DirectX 12, Vulkan ou Metal foi encontrada")
        maximo = int(self.adaptador.limits.get("max-buffer-size", 2 ** 28))
        self.dispositivo = self.adaptador.request_device_sync(
            required_limits={"max-buffer-size": min(maximo, 2 ** 30)})
        self.formato = formato
        self.cena, self.blocos, self._alvos = None, {}, {}
        self._rascunho, self._linhas_do_rascunho = None, 0
        self._destaques = {}  # estado -> [(tubo, bloco, quantos)] das faces, arestas e vértices
        d = self.dispositivo
        uso = wgpu.BufferUsage
        self.uniforme = d.create_buffer(size=112, usage=uso.UNIFORM | uso.COPY_DST)
        self._estados = np.zeros(1, "u4")
        self._layout = d.create_bind_group_layout(entries=[
            {"binding": 0, "visibility": wgpu.ShaderStage.VERTEX | wgpu.ShaderStage.FRAGMENT,
             "buffer": {"type": "uniform"}},
            {"binding": 1, "visibility": wgpu.ShaderStage.VERTEX, "buffer": {"type": "read-only-storage"}}])
        self._layout_atlas = d.create_bind_group_layout(entries=[
            {"binding": 0, "visibility": wgpu.ShaderStage.FRAGMENT, "texture": {"sample_type": "float"}},
            {"binding": 1, "visibility": wgpu.ShaderStage.FRAGMENT, "sampler": {"type": "filtering"}}])
        modulo = d.create_shader_module(code=WGSL)
        layout = d.create_pipeline_layout(bind_group_layouts=[self._layout, self._layout_atlas])

        def tubo(entrada, saida, alvo, amostras, grava=True, mistura=False, sempre=False):
            tipo, passo, formatos = BLOCOS[entrada]
            cor = {"format": alvo}
            if mistura:
                cor["blend"] = MISTURA
            return d.create_render_pipeline(
                layout=layout,
                vertex={"module": modulo, "entry_point": entrada, "buffers": [
                    {"array_stride": tipo.itemsize, "step_mode": passo, "attributes": _atributos(tipo, formatos)}]},
                primitive={"topology": "triangle-list", "cull_mode": "none"},
                depth_stencil={"format": PROFUNDIDADE, "depth_write_enabled": grava, "depth_compare": "always" if sempre else "less-equal"},
                multisample={"count": amostras},
                fragment={"module": modulo, "entry_point": saida, "targets": [cor]})

        self.tubos = {
            "malha": tubo("malha", "cor_da_face", formato, AMOSTRAS),
            "linha": tubo("linha", "cor_da_linha", formato, AMOSTRAS),
            "letra": tubo("letra", "cor_da_letra", formato, AMOSTRAS, grava=False, mistura=True),
            "vidro": tubo("malha", "cor_da_face", formato, AMOSTRAS, grava=False, mistura=True),
            "destaque": tubo("malha", "cor_da_face", formato, AMOSTRAS, grava=False),
            "rascunho": tubo("linha", "cor_da_linha", formato, AMOSTRAS, grava=False, sempre=True)}
        self.tubos_numero = {nome: tubo(nome, "numero", "r32uint", 1) for nome in BLOCOS}
        self.tubos_numero["vidro"] = self.tubos_numero["malha"]
        self.carregar_atlas(np.zeros((4, 4), "u1"))
        self._ligar_estados(1)

    # --- blocos na placa ---------------------------------------------------------------------
    def _ligar_estados(self, quantos):
        novos = np.zeros(max(quantos, 1), "u4")
        novos[:min(len(novos), len(self._estados))] = self._estados[:len(novos)]
        self._estados = novos
        uso = wgpu.BufferUsage
        self._bloco_estados = self.dispositivo.create_buffer_with_data(data=novos, usage=uso.STORAGE | uso.COPY_DST)
        self.grupo = self.dispositivo.create_bind_group(layout=self._layout, entries=[
            {"binding": 0, "resource": {"buffer": self.uniforme, "offset": 0, "size": 112}},
            {"binding": 1, "resource": {"buffer": self._bloco_estados, "offset": 0, "size": novos.nbytes}}])

    def carregar_atlas(self, imagem):
        """Imagem (altura, largura) de 8 bits com todos os textos; os níveis menores evitam o serrilhado de longe."""
        niveis = [imagem]
        while len(niveis) < 5 and min(niveis[-1].shape) >= 4 and not (niveis[-1].shape[0] % 2 or niveis[-1].shape[1] % 2):
            i = niveis[-1].astype("u2")
            niveis.append(((i[::2, ::2] + i[1::2, ::2] + i[::2, 1::2] + i[1::2, 1::2]) // 4).astype("u1"))
        d, uso = self.dispositivo, wgpu.TextureUsage
        altura, largura = imagem.shape
        textura = d.create_texture(size=(largura, altura, 1), format="r8unorm", mip_level_count=len(niveis),
                                   usage=uso.TEXTURE_BINDING | uso.COPY_DST)
        for n, nivel in enumerate(niveis):
            d.queue.write_texture({"texture": textura, "mip_level": n}, np.ascontiguousarray(nivel),
                                  {"bytes_per_row": nivel.shape[1], "rows_per_image": nivel.shape[0]},
                                  (nivel.shape[1], nivel.shape[0], 1))
        filtro = d.create_sampler(mag_filter="linear", min_filter="linear", mipmap_filter="linear")
        self.grupo_atlas = d.create_bind_group(layout=self._layout_atlas, entries=[
            {"binding": 0, "resource": textura.create_view()}, {"binding": 1, "resource": filtro}])

    def carregar(self, cena, objetos):
        """Troca a cena. ``objetos``: maior número de objeto."""
        self.cena, uso = cena, wgpu.BufferUsage
        self._divisao = regras.blocos(cena)
        self._espessura = float(cena["linhas"]["largura"].max()) if len(cena["linhas"]) else 0.0
        self.blocos = {
            nome: self.dispositivo.create_buffer_with_data(data=dados, usage=papel) if len(dados) else None
            for nome, dados, papel in (("vertices", cena["vertices"], uso.VERTEX), ("indices", cena["indices"], uso.INDEX),
                                       ("linhas", cena["linhas"], uso.VERTEX), ("textos", cena["textos"], uso.VERTEX))}
        if objetos + 1 != len(self._estados):
            self._ligar_estados(objetos + 1)

    def rascunho(self, linhas):
        """Linhas (vetor ``LINHA``) por cima de tudo, até a próxima chamada: o que está sendo feito com o mouse."""
        self._linhas_do_rascunho = len(linhas)
        self._rascunho = self.dispositivo.create_buffer_with_data(data=linhas, usage=wgpu.BufferUsage.VERTEX) if len(
            linhas) else None

    def destacar(self, linhas, faces, estado):
        """Pinta faces (vetor ``VERTICE``) no lugar delas e arestas e vértices (``LINHA``) por cima, até a próxima chamada.

        Args:
            estado: ``SELECIONADO`` ou ``REALCADO``; cada um tem o seu destaque, o selecionado por cima.
        """
        self._destaques[estado] = [
            (tubo, self.dispositivo.create_buffer_with_data(data=dados, usage=wgpu.BufferUsage.VERTEX), len(dados))
            for tubo, dados in (("destaque", faces), ("rascunho", linhas)) if len(dados)]

    def marcar(self, numeros, estado):
        """Só estes objetos ficam com o estado (``SELECIONADO`` ou ``REALCADO``)."""
        novos = self._estados & ~np.uint32(estado)
        numeros = [n for n in numeros if 0 < n < len(novos)]
        novos[numeros] |= np.uint32(estado)
        if (novos != self._estados).any():
            self._estados = novos
            self.dispositivo.queue.write_buffer(self._bloco_estados, 0, novos)
            return True
        return False

    # --- desenho ------------------------------------------------------------------------------
    def _alvo(self, nome, tamanho, formato, amostras, uso=0):
        chave = (tamanho, formato, amostras)
        guardado = self._alvos.get(nome)
        if guardado is None or guardado[0] != chave:
            textura = self.dispositivo.create_texture(size=(*tamanho, 1), format=formato, sample_count=amostras,
                                                      usage=wgpu.TextureUsage.RENDER_ATTACHMENT | uso)
            guardado = self._alvos[nome] = (chave, textura, textura.create_view())
        return guardado

    def _uniforme(self, camera, tamanho, escala, mira=(0.0, 0.0, 1.0, 1.0), plano=False):
        dados = np.zeros(28, "f4")
        dados[:16] = camera.matriz(tamanho[0] / tamanho[1]).T.ravel()
        dados[16:19] = camera.eixos()[2]
        dados[19] = 0.0 if plano else 1.0
        dados[20:24] = (*tamanho, escala, 1.0 if plano else escala)
        dados[24:28] = mira
        self.dispositivo.queue.write_buffer(self.uniforme, 0, dados)
        folga = 2.0 * (max(self._espessura * escala, dados[23]) + 2.0)  # a linha grossa passa da ponta e dos lados
        self.vistos = regras.na_tela(self._divisao, camera.matriz(tamanho[0] / tamanho[1]), mira,
                                     (folga / tamanho[0], folga / tamanho[1]))

    def _chamadas(self, passe, tubos):
        """Só os trechos de ``vistos``: o que está fora da janela não vai para a placa."""
        passe.set_bind_group(0, self.grupo)
        passe.set_bind_group(1, self.grupo_atlas)
        blocos, vistos = self.blocos, self.vistos

        def malha(tubo, trechos):
            if trechos:
                passe.set_pipeline(tubos[tubo])
                passe.set_vertex_buffer(0, blocos["vertices"])
                passe.set_index_buffer(blocos["indices"], "uint32")
                for inicio, fim in trechos:
                    passe.draw_indexed(fim - inicio, 1, inicio)

        malha("malha", vistos["indices"])
        for tubo, nome in (("linha", "linhas"), ("letra", "textos")):
            if vistos[nome]:
                passe.set_pipeline(tubos[tubo])
                passe.set_vertex_buffer(0, blocos[nome])
                for inicio, fim in vistos[nome]:
                    passe.draw(6, fim - inicio, 0, inicio)
        malha("vidro", vistos["vidros"])

    def desenhar(self, camera, destino, tamanho, escala=1.0, fundo=(1.0, 1.0, 1.0, 1.0), plano=False):
        """Desenha num ``GPUTextureView`` do formato dado na criação; tamanho em pixels físicos.

        Args:
            escala: pixels por unidade da largura das linhas.
            plano: a folha: a largura das linhas é a do papel (mm) e a altura de cada parte já dá a ordem.
        """
        if self.cena is None:
            return
        self._uniforme(camera, tamanho, escala, plano=plano)
        cor = self._alvo("cor", tamanho, self.formato, AMOSTRAS)
        fundura = self._alvo("fundura", tamanho, PROFUNDIDADE, AMOSTRAS)
        comandos = self.dispositivo.create_command_encoder()
        passe = comandos.begin_render_pass(
            color_attachments=[{"view": cor[2], "resolve_target": destino, "load_op": "clear", "store_op": "discard",
                                "clear_value": fundo}],
            depth_stencil_attachment={"view": fundura[2], "depth_load_op": "clear", "depth_store_op": "discard",
                                      "depth_clear_value": 1.0})
        self._chamadas(passe, self.tubos)
        for estado in (REALCADO, SELECIONADO):
            for tubo, bloco, quantos in self._destaques.get(estado, ()):
                passe.set_pipeline(self.tubos[tubo])
                passe.set_vertex_buffer(0, bloco)
                passe.draw(*((6, quantos) if tubo == "rascunho" else (quantos,)))
        if self._rascunho is not None:
            passe.set_pipeline(self.tubos["rascunho"])
            passe.set_vertex_buffer(0, self._rascunho)
            passe.draw(6, self._linhas_do_rascunho)
        passe.end()
        self.dispositivo.queue.submit([comandos.finish()])

    def objeto_em(self, camera, x, y, tamanho, escala=1.0):
        """Número do objeto no pixel (x, y), ou 0."""
        if self.cena is None:
            return 0
        largura, altura = tamanho
        mira = (2.0 * (x + 0.5) / largura - 1.0, 1.0 - 2.0 * (y + 0.5) / altura, largura / LADO_ALVO, altura / LADO_ALVO)
        self._uniforme(camera, tamanho, escala, mira)
        lado = (LADO_ALVO, LADO_ALVO)
        alvo = self._alvo("numeros", lado, "r32uint", 1, wgpu.TextureUsage.COPY_SRC)
        fundura = self._alvo("fundura_numeros", lado, PROFUNDIDADE, 1)
        comandos = self.dispositivo.create_command_encoder()
        passe = comandos.begin_render_pass(
            color_attachments=[{"view": alvo[2], "load_op": "clear", "store_op": "store", "clear_value": (0, 0, 0, 0)}],
            depth_stencil_attachment={"view": fundura[2], "depth_load_op": "clear", "depth_store_op": "discard",
                                      "depth_clear_value": 1.0})
        self._chamadas(passe, self.tubos_numero)
        passe.end()
        self.dispositivo.queue.submit([comandos.finish()])
        dados = self.dispositivo.queue.read_texture(
            {"texture": alvo[1]}, {"bytes_per_row": LADO_ALVO * 4, "rows_per_image": LADO_ALVO}, (*lado, 1))
        return regras.mais_perto_do_centro(np.frombuffer(dados, "u4").reshape(LADO_ALVO, LADO_ALVO))

    def imagem(self, camera, tamanho, ler=True, **opcoes):
        """Desenha fora da tela e espera a placa terminar; com ``ler``, devolve (altura, largura, BGRA).

        Sem ``ler``, devolve os segundos que o processador gastou preparando o quadro.
        """
        saida = self._alvo("imagem", tamanho, self.formato, 1, wgpu.TextureUsage.COPY_SRC)
        inicio = time.perf_counter()
        self.desenhar(camera, saida[2], tamanho, **opcoes)
        gasto = time.perf_counter() - inicio
        lado = tamanho if ler else (1, 1)  # ler um pixel já obriga a esperar o fim do desenho
        dados = self.dispositivo.queue.read_texture(
            {"texture": saida[1]}, {"bytes_per_row": lado[0] * 4, "rows_per_image": lado[1]}, (*lado, 1))
        if not ler:
            return gasto
        return np.frombuffer(dados, "u1").reshape(lado[1], lado[0], 4)
