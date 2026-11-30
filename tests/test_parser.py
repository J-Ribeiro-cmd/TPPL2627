# Testes do parser. Correr a partir da raiz do repositorio:
#   python3 tests/test_parser.py
import os
import sys

PASTA_TESTES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(PASTA_TESTES, '..', 'src'))

from parser import analisar, parser


# ---------- passo 1: estrutura e declaracoes ----------

def test_programa_vazio():
    assert analisar("PROGRAM T\nEND") == ('PROGRAMA', 'T', [], [])

def test_linhas_em_branco_e_comentarios():
    codigo = "\n\nC comentario\n      PROGRAM T\n\n   \n      END\n\n"
    assert analisar(codigo) == ('PROGRAMA', 'T', [], [])

def test_declaracoes():
    codigo = "PROGRAM T\nINTEGER N, I, NUMS(5)\nREAL X\nlogical ok ! comentario\nEND"
    assert analisar(codigo) == ('PROGRAMA', 'T', [
        ('DECL', 'INTEGER', [('VAR', 'N'), ('VAR', 'I'), ('ARRAY', 'NUMS', 5)]),
        ('DECL', 'REAL', [('VAR', 'X')]),
        ('DECL', 'LOGICAL', [('VAR', 'OK')])], [])


# ---------- passo 2: labels, atribuicoes e expressoes ----------

def instrucoes(corpo):
    "Analisa um programa com estas instrucoes e devolve a lista (label, comando)"
    arvore = analisar("PROGRAM T\n" + corpo + "\nEND")
    assert arvore is not None, parser.erros
    return arvore[3]

def expressao(texto):
    "Devolve a arvore da expressao em X = texto"
    return instrucoes("X = " + texto)[0][1][2]

def test_atribuicao_simples():
    assert instrucoes("FAT = 1") == [(None, ('ATRIB', ('VAR', 'FAT'), ('INT', 1)))]

def test_atribuicao_array():
    assert instrucoes("NUMS(I+1) = TEMP") == [(None, ('ATRIB',
        ('INDICE', 'NUMS', [('BINOP', '+', ('VAR', 'I'), ('INT', 1))]), ('VAR', 'TEMP')))]

def test_label():
    assert instrucoes("   20 TROCOU = .FALSE.") == [(20, ('ATRIB', ('VAR', 'TROCOU'), ('LOGICO', False)))]

def test_declaracoes_e_instrucoes_com_linhas_em_branco():
    arvore = analisar("PROGRAM T\nINTEGER A\n\nA = 1\n   \nC comentario\nA = 2\nEND")
    assert arvore == ('PROGRAMA', 'T', [('DECL', 'INTEGER', [('VAR', 'A')])],
                      [(None, ('ATRIB', ('VAR', 'A'), ('INT', 1))), (None, ('ATRIB', ('VAR', 'A'), ('INT', 2)))])

def test_prioridade_aritmetica():
    # 1 + 2 * 3 = 1 + (2 * 3)
    assert expressao("1 + 2 * 3") == ('BINOP', '+', ('INT', 1), ('BINOP', '*', ('INT', 2), ('INT', 3)))
    # 10 - 2 - 3 = (10 - 2) - 3
    assert expressao("10 - 2 - 3") == ('BINOP', '-', ('BINOP', '-', ('INT', 10), ('INT', 2)), ('INT', 3))

def test_potencia_a_direita():
    # 2 ** 3 ** 2 = 2 ** (3 ** 2)
    assert expressao("2 ** 3 ** 2") == ('BINOP', '**', ('INT', 2), ('BINOP', '**', ('INT', 3), ('INT', 2)))

def test_menos_unario():
    # -A ** 2 = -(A ** 2)
    assert expressao("-A ** 2") == ('NEG', ('BINOP', '**', ('VAR', 'A'), ('INT', 2)))
    assert expressao("N - 1") == ('BINOP', '-', ('VAR', 'N'), ('INT', 1))

def test_parenteses():
    assert expressao("(1 + 2) * 3") == ('BINOP', '*', ('BINOP', '+', ('INT', 1), ('INT', 2)), ('INT', 3))

def test_logicas_e_relacionais():
    # do ex3_primo.f: I .LE. (NUM/2) .AND. ISPRIM
    assert expressao("I .LE. (NUM/2) .AND. ISPRIM") == ('BINOP', '.AND.',
        ('BINOP', '.LE.', ('VAR', 'I'), ('BINOP', '/', ('VAR', 'NUM'), ('INT', 2))), ('VAR', 'ISPRIM'))
    # .NOT. A .OR. B = (.NOT. A) .OR. B
    assert expressao(".NOT. A .OR. B") == ('BINOP', '.OR.', ('NOT', ('VAR', 'A')), ('VAR', 'B'))
    # do ex6_ordena.f: TROCOU .AND. N .GT. 1
    assert expressao("TROCOU .AND. N .GT. 1") == ('BINOP', '.AND.', ('VAR', 'TROCOU'),
        ('BINOP', '.GT.', ('VAR', 'N'), ('INT', 1)))

def test_funcao_e_array_em_expressoes():
    assert expressao("MOD(NUM, I) .EQ. 0") == ('BINOP', '.EQ.',
        ('INDICE', 'MOD', [('VAR', 'NUM'), ('VAR', 'I')]), ('INT', 0))
    assert expressao("NUMS(I) .GT. NUMS(I+1)")[0] == 'BINOP'

def test_literais():
    assert expressao("3.14") == ('REAL', 3.14)
    assert expressao(".true.") == ('LOGICO', True)
    assert expressao("'abc'") == ('STRING', 'abc')


# ---------- erros ----------

def test_relacionais_encadeados():
    # A .LT. B .LT. C nao e Fortran valido (nonassoc)
    assert analisar("PROGRAM T\nX = A .LT. B .LT. C\nEND") is None

def test_expressao_incompleta():
    assert analisar("PROGRAM T\nX = 1 +\nEND") is None
    assert parser.erros == ["Erro sintatico na linha 2: fim de linha inesperado"]

def test_declaracao_depois_de_instrucao():
    # em Fortran 77 as declaracoes vem antes das instrucoes
    assert analisar("PROGRAM T\nX = 1\nINTEGER X\nEND") is None


def test_declaracao_sem_variaveis():
    assert analisar("PROGRAM T\nINTEGER\nEND") is None
    assert parser.erros == ["Erro sintatico na linha 2: fim de linha inesperado"]

def test_falta_virgula():
    assert analisar("PROGRAM T\nINTEGER A B\nEND") is None
    assert parser.erros == ["Erro sintatico na linha 2: token inesperado 'B'"]

def test_falta_end():
    assert analisar("PROGRAM T\nINTEGER A\n") is None
    assert parser.erros == ["Erro sintatico: fim de ficheiro inesperado"]


# ---------- correr todos os testes ----------

if __name__ == '__main__':
    import io, contextlib
    testes = [(nome, f) for nome, f in list(globals().items()) if nome.startswith('test_')]
    falhas = 0
    for nome, f in testes:
        try:
            with contextlib.redirect_stdout(io.StringIO()):   # esconde os prints dos erros
                f()
            print(f"OK      {nome}")
        except AssertionError as e:
            falhas += 1
            print(f"FALHOU  {nome}: {e}")
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")
    sys.exit(1 if falhas else 0)
