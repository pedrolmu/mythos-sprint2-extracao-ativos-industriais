import unittest

from VC_S4_analise import extrair_campos, extrair_campos_associados


class AssociacaoDeCamposTests(unittest.TestCase):
    def test_associa_unidade_e_valor_em_blocos_separados(self):
        campos = extrair_campos_associados(["Motor", "H.P.", "1/2", "AMPS", "2/1", "HZ", "60"])
        self.assertEqual((campos["hp"], campos["corrente"], campos["frequencia"]), ("0.5", "2/1", "60"))

    def test_associa_cabecalho_a_primeira_linha_coerente(self):
        campos = extrair_campos_associados(["V", "Hz", "kW", "A", "230", "50", "1.2", "2.1"])
        self.assertEqual((campos["tensao"], campos["frequencia"], campos["kw"], campos["corrente"]),
                         ("230", "50", "1.2", "2.1"))

    def test_rejeita_cabecalho_incompleto(self):
        campos = extrair_campos_associados(["V", "Hz", "kW", "230", "DUTY", "1.2"])
        self.assertIsNone(campos["tensao"])
        self.assertIsNone(campos["kw"])

    def test_mantem_omissao_quando_valores_concorrem(self):
        campos = extrair_campos_associados(["Hz", "50", "MOTOR", "Hz", "60"])
        self.assertIsNone(campos["frequencia"])

    def test_preserva_extracao_anterior_sem_mutar(self):
        linhas = ["MOTOR", "380 V", "VOLTS", "220"]
        anterior = extrair_campos(linhas)
        depois = extrair_campos_associados(linhas, anterior)
        self.assertEqual(anterior["tensao"], "380")
        self.assertEqual(depois["tensao"], "380")
        self.assertIsNot(anterior, depois)

    def test_separa_codigo_de_modelo_do_rotulo(self):
        self.assertEqual(extrair_campos_associados(["CAT. NO.", "M2020-A"])["modelo"], "M2020-A")
        self.assertIsNone(extrair_campos_associados(["MODEL#", "O"])["modelo"])


if __name__ == "__main__":
    unittest.main()
