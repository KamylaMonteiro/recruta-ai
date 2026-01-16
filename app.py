import os
import streamlit as st
import pandas as pd
import uuid
from st_aggrid import AgGrid, GridOptionsBuilder, ColumnsAutoSizeMode
from database import AnalyzeDatabase
from ai import GroqClient
from helper import extract_data_analysis, read_uploaded_file
from models.resum import Resum

database = AnalyzeDatabase()
ai = GroqClient()

st.set_page_config(layout="wide", page_title="Analisador de CVs IA", page_icon=":brain:")


if 'analise_pronta' not in st.session_state:
    st.session_state.analise_pronta = False
if 'job_id_atual' not in st.session_state:
    st.session_state.job_id_atual = None

st.title("Recruta AI")

# INTERFACE DE ENTRADA
with st.container():
    with st.form("form_rh", clear_on_submit=False):
        col1, col2 = st.columns([1, 1])
        with col1:
            job_name = st.text_input("Nome da Vaga")
            job_desc = st.text_area("Descrição da Vaga", height=250)
        with col2:
            st.write("Upload de Currículos")
            uploaded_files = st.file_uploader("Subir Currículos (PDF)", type="pdf", accept_multiple_files=True)
            st.info("Por segurança, o sistema apagará os arquivos PDF automaticamente assim que a análise for concluída.")
        
        submit_button = st.form_submit_button("Iniciar Análise", use_container_width=True)

# LÓGICA DE PROCESSAMENTO
if submit_button:
    if not job_name or not job_desc or not uploaded_files:
        st.error("Preencha todos os campos e suba ao menos um currículo.")
    else:
        
        job_id = str(uuid.uuid4())
        st.session_state.job_id_atual = job_id
        job_obj = {"id": job_id, "name": job_name, "main_activities": job_desc, "prerequisites": "", "differentials": ""}
        database.jobs.insert(job_obj)

        progress_bar = st.progress(0)
        status_text = st.empty()

        for idx, file in enumerate(uploaded_files):
            status_text.text(f"Processando currículo {idx+1} de {len(uploaded_files)}: {file.name}")
            
            os.makedirs("curriculos", exist_ok=True)
            path = os.path.join("curriculos", file.name)
            with open(path, "wb") as f:
                f.write(file.getbuffer())

            try:
                # extrai os dados do PDF
                text_content = read_uploaded_file(path)
                resum_text = ai.resume_cv(text_content)
                opinion = ai.generate_opnion(text_content, job_obj)
                
                try:
                    score = ai.generate_score(resum_text, job_obj)
                except:
                    score = 0.0 
                
                resum_id = str(uuid.uuid4())
                database.resums.insert(Resum(
                    id=resum_id, 
                    job_id=job_id, 
                    content=resum_text, 
                    opnion=opinion, 
                    file="DELETADO_POR_SEGURANCA" 
                ).model_dump())
                
                database.analysis.insert(extract_data_analysis(resum_text, job_id, resum_id, score).model_dump())
            
            except Exception as e:
                st.warning(f"Erro ao processar {file.name}: {e}")
            
            finally:
                # Deleta o PDF após o uso
                if os.path.exists(path):
                    os.remove(path)

            progress_bar.progress((idx + 1) / len(uploaded_files))
        
        st.session_state.analise_pronta = True
        status_text.success(f"Análise de {len(uploaded_files)} currículo(s) concluída!")
        st.rerun() 


if st.session_state.analise_pronta and st.session_state.job_id_atual:
    st.markdown("---")
    results = database.get_analysis_by_job_id(st.session_state.job_id_atual)

    if results:
        # GRÁFICO DE CLASSIFICAÇÃO 
        st.subheader("Classificação dos Candidatos")
        chart_df = pd.DataFrame(results)[['name', 'score']].rename(columns={'name': 'Nome', 'score': 'Score'})
        st.bar_chart(chart_df, x="Nome", y="Score", color="Nome", horizontal=True)
        
        st.markdown("---")
        st.subheader("Ranking Detalhado")

        df = pd.DataFrame(results)
        for col in ['education', 'skills', 'languages']:
            if col in df.columns:
                df[col] = df[col].apply(lambda x: ", ".join(x) if isinstance(x, list) else str(x))

        df_view = df.rename(columns={'name': 'Nome', 'score': 'Score'}).sort_values(by='Score', ascending=False)
        
        gb = GridOptionsBuilder.from_dataframe(df_view)
        gb.configure_selection(selection_mode="multiple", use_checkbox=True)
        grid_resp = AgGrid(
            df_view, 
            gridOptions=gb.build(), 
            update_on=['selectionChanged'], 
            columns_auto_size_mode=ColumnsAutoSizeMode.FIT_CONTENTS, 
            theme='streamlit'
        )

        # ANÁLISE CRÍTICA
        selected_rows = grid_resp.get('selected_rows', [])
        if not isinstance(selected_rows, pd.DataFrame):
            selected_rows = pd.DataFrame(selected_rows)

        if not selected_rows.empty:
            st.divider()
            cols = st.columns(len(selected_rows))
            for i, (_, row) in enumerate(selected_rows.iterrows()):
                with cols[i]:
                    if info := database.get_resum_by_id(row['resum_id']):
                        with st.container(border=True):
                            st.header(row['Nome'])
                            st.markdown(info.get('content')) 
                            st.divider()
                            st.subheader("ANÁLISE CRÍTICA")
                            st.markdown(info.get('opnion')) 
                                    
# poetry run streamlit run app.py