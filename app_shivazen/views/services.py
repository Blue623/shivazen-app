import logging
from django.shortcuts import render
from django.db import OperationalError, ProgrammingError
from ..models import Procedimento, Preco, Produto, CategoriaProduto


# --- REGRAS DE NEGÓCIO (CONSTANTES) ---
# Tirar do meio da função ajuda na manutenção do código
NOMES_FACIAIS = [
    'Limpeza de Pele Profunda', 'Preenchimento Facial', 'Harmonização Facial',
    'Bioestimulador de Colágeno', 'Toxina Botulínica (Botox)', 'Peeling Químico',
    'Fototerapia LED', 'Microagulhamento', 'Skinbooster', 'Laser Fracionado'
]


def _get_procedimentos_com_preco(tipo='facial'):
    """
    OTIMIZAÇÃO: Busca procedimentos e mapeia preços de forma eficiente.
    REGRA DE NEGÓCIO: Separa Facial de Corporal e prioriza preço genérico.
    """
    procedimentos_enriquecidos = []

    try:
        # 1. Filtro de Categoria
        base_query = Procedimento.objects.filter(ativo=True)
        if tipo == 'facial':
            procedimentos = base_query.filter(nome__in=NOMES_FACIAIS)
        else:
            procedimentos = base_query.exclude(nome__in=NOMES_FACIAIS)

        # 2. Otimização de Performance (Evita milhares de idas ao banco)
        proc_ids = procedimentos.values_list('id_procedimento', flat=True)

        # Busca preços ordenando para que o 'profissional IS NULL' venha primeiro
        precos = Preco.objects.filter(
            procedimento_id__in=proc_ids).order_by('profissional')

        preco_map = {}
        for p in precos:
            if p.procedimento_id not in preco_map:
                preco_map[p.procedimento_id] = p.valor

        # 3. Montagem dos Dados para a View
        for proc in procedimentos:
            procedimentos_enriquecidos.append({
                'id': proc.id_procedimento,
                'nome': proc.nome,
                'descricao': proc.descricao or '',
                'duracao_minutos': proc.duracao_minutos,
                'preco': float(preco_map.get(proc.id_procedimento, 0)),
            })

    except (OperationalError, ProgrammingError) as e:
        logger.error(f"Erro de banco de dados em Procedimentos: {e}")
        return []  # Segurança: Retorna lista vazia para não quebrar o site

    return procedimentos_enriquecidos

# --- PRODUTOS E CATEGORIAS ---


def obter_produtos_e_categorias():
    """
    OTIMIZAÇÃO: Usa select_related para fazer um JOIN em SQL.
    """
    try:
        produtos = list(Produto.objects.filter(ativo=True, preco_venda__gt=0).select_related('categoria').order_by('nome'))
        categorias = list(CategoriaProduto.objects.filter(ativo=True).order_by('nome'))
        return produtos, categorias
    except Exception as e:
        logger.error(f"Erro ao obter_produtos_e_categorias: {e}")
        return [], []


def servicos_faciais(request):
    """Página de serviços faciais com dados reais."""
    context = {
        'procedimentos': _get_procedimentos_com_preco('facial'),
    }
    return render(request, 'servicos/faciais.html', context)


def servicos_corporais(request):
    """Página de serviços corporais com dados reais."""
    context = {
        'procedimentos': _get_procedimentos_com_preco('corporal'),
    }
    return render(request, 'servicos/corporais.html', context)


def servicos_produtos(request):
    """Página de produtos/dermocosméticos."""
    produtos, categorias = obter_produtos_e_categorias()
    context = {
        'produtos': produtos,
        'categorias': categorias,
    }
    return render(request, 'servicos/produtos.html', context)
