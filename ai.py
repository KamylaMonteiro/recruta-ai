import re
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

class GroqClient:
    def __init__(self, model_id="llama-3.3-70b-versatile"):
        self.model_id = model_id
        self.client = ChatGroq(model=model_id)

    def generate_response(self, prompt):
        response = self.client.invoke(prompt)
        return response.content

    def resume_cv(self, cv):
        prompt = f'''
            **Solicitação de Resumo de Currículo em Markdown:**
            
            # Curriculo do candidato para resumir:
            
            {cv}

            Por favor, gere um resumo do currículo fornecido seguindo rigorosamente o modelo abaixo.

            **Formato de Output Esperado:**

            ```markdown
            ## Nome Completo
            nome_completo aqui

            ## Experiência
            experiencia aqui

            ## Habilidades 
            habilidades aqui

            ## Educação 
            educacao aqui

            ## Idiomas 
            idiomas aqui
            ```
            '''
        result_raw = self.generate_response(prompt=prompt)
        try:
            result = result_raw.split('```markdown')[1].split('```')[0]
        except:
            result = result_raw
        return result

    def generate_score(self, cv, job, max_attempts=10):
        job_main = job.get('main_activities', '')
        job_pre = job.get('prerequisites', 'Não informado')
        job_diff = job.get('differentials', 'Não informado')

        prompt = f'''
            **Objetivo:** Avaliar um currículo com base em requisitos estruturados. Nota máxima: 10.0.

            **Dados da Vaga:**
            - **Atividades Principais:** {job_main}
            - **Requisitos Obrigatórios:** {job_pre}
            - **Diferenciais:** {job_diff}

            **Instruções de Cálculo:**
            1. **Experiência (30%)**: Relevância direta com as atividades.
            2. **Habilidades Técnicas (25%)**: Alinhamento com requisitos obrigatórios.
            3. **Educação (10%)**: Formação necessária.
            4. **Idiomas (10%)**.
            5. **Pontos Fortes (15%)**: Presença de diferenciais.
            6. **Atenção**: Se o candidato não possuir os "Requisitos Obrigatórios", a nota final deve ser penalizada severamente.

            **Currículo:**
            {cv}

            **Output Esperado:**
            Pontuação Final: x.x
        '''
        
        for attempt in range(max_attempts):
            result_raw = self.generate_response(prompt=prompt)
            score = self.extract_score_from_result(result_raw)
            if score is not None:
                return score
            print(f"Tentativa {attempt + 1} falhou. Tentando novamente...")
        
        return 0.0

    def extract_score_from_result(self, result_raw):
        pattern = r"(?i)Pontuação Final[:\s]*([\d,.]+)"
        match = re.search(pattern, result_raw)
        if match:
            score_str = match.group(1).strip().replace(',', '.')
            if score_str.endswith('.'): score_str = score_str[:-1]
            try:
                return float(score_str)
            except ValueError:
                return None
        return None

    def generate_opnion(self, cv, job):
        prompt = f'''
            Você é um Recrutador Sênior. Analise o currículo abaixo comparando-o com os requisitos da vaga.
            
            **Vaga:**
            - Atividades: {job.get('main_activities')}
            - Obrigatórios: {job.get('prerequisites')}
            - Diferenciais: {job.get('differentials')}

            **Análise detalhada esperada:**
            1. **Pontos de Alinhamento**
            2. **Pontos de Desalinhamento**
            3. **Pontos de Atenção**

            **Currículo:**
            {cv}
        '''
        return self.generate_response(prompt=prompt)