import streamlit as st
import google.generativeai as genai
import vertexai, base64
from vertexai.generative_models import GenerativeModel, Part
from pypdf import PdfReader, PdfWriter, PdfMerger
import os, time, tempfile


def page_setup():
    st.header("Chat with different types of media/files!", anchor=False, divider="blue")

    hide_menu_style = """
            <style>
            #MainMenu {visibility: hidden;}
            </style>
            """
    st.markdown(hide_menu_style, unsafe_allow_html=True)


def get_typeofpdf():
    st.sidebar.header("Select type of Media", divider='orange')
    
    
        
    typepdf = st.sidebar.radio("Choose one:",
                               (
                                "Images",
                                "Video, mp4 file",
                                "Audio files"))
    return typepdf


def get_llminfo():
    st.sidebar.header("Options", divider='rainbow')
    tip1="Select a model you want to use."
    model = st.sidebar.radio("Choose LLM:",
                                  ("gemini-1.5-flash",
                                   "gemini-1.5-pro",
                                   ), help=tip1)
    tip2="Lower temperatures are good for prompts that require a less open-ended or creative response, while higher temperatures can lead to more diverse or creative results. A temperature of 0 means that the highest probability tokens are always selected."
    temp = st.sidebar.slider("Temperature:", min_value=0.0,
                                    max_value=2.0, value=1.0, step=0.25, help=tip2)
    tip3="Used for nucleus sampling. Specify a lower value for less random responses and a higher value for more random responses."
    topp = st.sidebar.slider("Top P:", min_value=0.0,
                             max_value=1.0, value=0.94, step=0.01, help=tip3)
    tip4="Number of response tokens, 8194 is limit."
    maxtokens = st.sidebar.slider("Maximum Tokens:", min_value=100,
                                  max_value=5000, value=2000, step=100, help=tip4)
    return model, temp, topp, maxtokens
    
 
def main():
    page_setup()
    typepdf = get_typeofpdf()
    model, temperature, top_p,  max_tokens = get_llminfo()
    
    if typepdf == "PDF files":
        uploaded_files = st.file_uploader("Choose 1 or more files",  accept_multiple_files=True)
           
        if uploaded_files:
            path_to_files = '/Users/....'
            writer = PdfWriter()
            for file in uploaded_files:
                reader = PdfReader(file)
                for page in reader.pages:
                    writer.add_page(page)

            os.chdir(path_to_files)
            fullfile = "merged_all_pages.pdf"
            with open(fullfile, "wb") as output:
                writer.write(output)
            
            combined_file = os.path.join(path_to_files, fullfile)
            st.write(combined_file)
            with open(combined_file, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode()
                   
            file_1 = Part.from_data(
                mime_type="application/pdf",
                data=base64.b64decode(encoded_string))

            generation_config = {
              "temperature": temperature,
              "top_p": top_p,
              "max_output_tokens": max_tokens,
              #"response_mime_type": "text/plain",
              }
            model = GenerativeModel(
              model_name=model,
              generation_config=generation_config,)
            st.write(f"Total tokens submitted: {model.count_tokens(file_1)}") 
            question = st.text_input("Enter your question and hit return.")
            if question:
                response = model.generate_content([question, file_1])
                st.markdown(response.text)
                
    elif typepdf == "Images":
        image_file = st.file_uploader("Upload your image file.")
        if image_file:
            # Create a temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(image_file.name)[1]) as tmp_file:
                tmp_file.write(image_file.getvalue())
                tmp_file_path = tmp_file.name
            
            # Upload the temporary file
            image_file_obj = genai.upload_file(path=tmp_file_path)
            
            while image_file_obj.state.name == "PROCESSING":
                time.sleep(10)
                image_file_obj = genai.get_file(image_file_obj.name)
            if image_file_obj.state.name == "FAILED":
                raise ValueError(image_file_obj.state.name)
            
            prompt2 = st.text_input("Enter your prompt.") 
            if prompt2:
                generation_config = {
                    "temperature": temperature,
                    "top_p": top_p,
                    "max_output_tokens": max_tokens,
                }
                model = genai.GenerativeModel(model_name=model, generation_config=generation_config)
                response = model.generate_content([image_file_obj, prompt2],
                                               request_options={"timeout": 600})
                st.markdown(response.text)
                
                # Cleanup
                genai.delete_file(image_file_obj.name)
                os.unlink(tmp_file_path)
           
    elif typepdf == "Video, mp4 file":
        st.write("Supported video formats: mp4, mov, avi")
        
        video_file = st.file_uploader(
            "Upload your video file",
            type=['mp4', 'mov', 'avi']
        )
        
        if video_file is not None:
            # Display the video file
            st.video(video_file)
            
            # Debug information
            st.write(f"File name: {video_file.name}")
            st.write(f"File type: {video_file.type}")
            
            try:
                # Create a temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(video_file.name)[1]) as tmp_file:
                    tmp_file.write(video_file.getvalue())
                    tmp_file_path = tmp_file.name
                
                # Upload the temporary file
                video_file_obj = genai.upload_file(path=tmp_file_path)
                
                with st.spinner('Processing video file...'):
                    retry_count = 0
                    max_retries = 5
                    
                    while video_file_obj.state.name == "PROCESSING" and retry_count < max_retries:
                        time.sleep(2)
                        video_file_obj = genai.get_file(video_file_obj.name)
                        retry_count += 1
                        st.write(f"Processing attempt {retry_count}/{max_retries}")
                    
                    if video_file_obj.state.name == "FAILED":
                        st.error("Failed to process video file. Please ensure it's in a supported format and try again.")
                        os.unlink(tmp_file_path)
                        return
                
                prompt3 = st.text_input("Enter your prompt.") 
                if prompt3:
                    model = genai.GenerativeModel(model_name=model)
                    with st.spinner('Analyzing video...'):
                        response = model.generate_content([video_file_obj, prompt3],
                                                      request_options={"timeout": 600})
                        st.markdown(response.text)
                    
                    # Cleanup
                    genai.delete_file(video_file_obj.name)
                    os.unlink(tmp_file_path)
                    
            except Exception as e:
                st.error(f"An error occurred: {str(e)}")
                if 'tmp_file_path' in locals():
                    os.unlink(tmp_file_path)
      
    elif typepdf == "Audio files":
        st.write("Supported audio formats: mp3, wav, m4a")
        
        audio_file = st.file_uploader(
            "Upload your audio file", 
            type=['mp3', 'wav', 'm4a']  # Specify accepted types
        )
        
        if audio_file is not None:
            # Display the audio file
            st.audio(audio_file)
            
            # Debug information
            st.write(f"File name: {audio_file.name}")
            st.write(f"File type: {audio_file.type}")
            
            try:
                # Create a temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(audio_file.name)[1]) as tmp_file:
                    tmp_file.write(audio_file.getvalue())
                    tmp_file_path = tmp_file.name
                
                # Upload the temporary file
                audio_file_obj = genai.upload_file(path=tmp_file_path)
                
                with st.spinner('Processing audio file...'):
                    retry_count = 0
                    max_retries = 5
                    
                    while audio_file_obj.state.name == "PROCESSING" and retry_count < max_retries:
                        time.sleep(2)
                        audio_file_obj = genai.get_file(audio_file_obj.name)
                        retry_count += 1
                        st.write(f"Processing attempt {retry_count}/{max_retries}")
                    
                    if audio_file_obj.state.name == "FAILED":
                        st.error("Failed to process audio file. Please ensure it's in a supported format and try again.")
                        os.unlink(tmp_file_path)
                        return
                
                prompt3 = st.text_input("Enter your prompt.") 
                if prompt3:
                    model = genai.GenerativeModel(model_name=model)
                    with st.spinner('Analyzing audio...'):
                        response = model.generate_content([audio_file_obj, prompt3],
                                                      request_options={"timeout": 600})
                        st.markdown(response.text)
                    
                    # Cleanup
                    genai.delete_file(audio_file_obj.name)
                    os.unlink(tmp_file_path)
                    
            except Exception as e:
                st.error(f"An error occurred: {str(e)}")
                if 'tmp_file_path' in locals():
                    os.unlink(tmp_file_path)
        

def switch_to_voice_bot():
    # Run the voice_stream.py script
    os.system(f"streamlit run {os.path.join('pages', 'voice_stream.py')}")


if __name__ == '__main__':
    GOOGLE_API_KEY = "AIzaSyBFGjPhVLSgH_MOvQHojicNRfeJwJaEpZk"
    PROJECT_ID = "your-project-id-here"  # Add your Google Cloud project ID
    genai.configure(api_key=GOOGLE_API_KEY)
    vertexai.init(project=PROJECT_ID, location="us-central1")
    main()
