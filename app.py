import streamlit as st
from openai import OpenAI, RateLimitError, APIError
from dotenv import load_dotenv
from PyPDF2 import PdfReader
from docx import Document
from io import BytesIO
import os
import base64
import mimetypes

# ------------------------------------------
# Streamlit Setup
# ------------------------------------------
st.set_page_config(
    page_title="Academic Improvement Assistant",
    page_icon="📘"
)

st.title("🎓 Academic Improvement Assistant")

st.write(
    "Upload your academic work and receive "
    "AI-powered improvement suggestions!"
)

# ------------------------------------------
# Load API Key
# ------------------------------------------
load_dotenv()

try:
    openai_api_key = st.secrets["OPENAI_API_KEY"]
except Exception:
    openai_api_key = os.getenv("OPENAI_API_KEY")

if not openai_api_key:
    st.error("OpenAI API key not found.")
    st.stop()

client = OpenAI(
    api_key=os.openai_api_key,
    max_retries=2,
    timeout=60.0
)

# ------------------------------------------
# Session State
# ------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

# ------------------------------------------
# Cached Document Extraction
# ------------------------------------------
@st.cache_data(show_spinner=False)
def extract_text(file_bytes, extension):

    text = ""

    if extension == "pdf":
        pdf = PdfReader(BytesIO(file_bytes))

        for page in pdf.pages:
            text += page.extract_text() or ""

    elif extension == "docx":
        doc = Document(BytesIO(file_bytes))

        text = "\n".join(
            p.text for p in doc.paragraphs
        )

    elif extension == "txt":
        text = file_bytes.decode("utf-8", errors="replace")

    return text


# ------------------------------------------
# File Upload
# ------------------------------------------
uploaded_file = st.file_uploader(
    "📁 Upload your file here:",
    type=["pdf", "docx", "txt", "jpg", "jpeg", "png"]
)

extracted_text = ""
image_uploaded = False
base64_image = None
image_mime = None

if uploaded_file:

    extension = uploaded_file.name.rsplit(".", 1)[-1].lower()
    file_bytes = uploaded_file.getvalue()

    if extension in ["pdf", "docx", "txt"]:

        try:
            extracted_text = extract_text(
                file_bytes, extension
            )

            if extracted_text.strip():
                st.success(
                    "✅ File text extracted successfully!"
                )
            else:
                st.warning(
                    "No readable text found in this file."
                )

        except Exception as e:
            st.error(f"Document extraction failed: {e}")

    elif extension in ["jpg", "jpeg", "png"]:

        image_uploaded = True

        image_mime = mimetypes.guess_type(
            uploaded_file.name
        )[0] or "image/jpeg"

        base64_image = base64.b64encode(
            file_bytes
        ).decode("utf-8")

        st.image(
            file_bytes,
            caption="Uploaded Academic Work",
            use_container_width=True
        )

        st.success("✅ Image uploaded successfully!")


# ------------------------------------------
# Feedback Prompt
# ------------------------------------------
with st.form("feedback_form"):

    user_input = st.text_input(
        "💬 What do you want feedback on?",
        placeholder=(
            "Technical clarity, completeness, "
            "project explanation, report structure..."
        )
    )

    submitted = st.form_submit_button(
        "Get Suggestions"
    )


# ------------------------------------------
# AI Response Function
# ------------------------------------------
def get_ai_feedback(prompt, image=None):

    if image:

        content = [
            {
                "type": "text",
                "text": prompt
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": image
                }
            }
        ]

        messages = [
            {
                "role": "system",
                "content": (
                    "You are an academic mentor. "
                    "Give constructive and subject-specific "
                    "improvement suggestions."
                )
            },
            {
                "role": "user",
                "content": content
            }
        ]

    else:

        messages = [
            {
                "role": "system",
                "content": (
                    "You are an academic mentor. "
                    "Give constructive, accurate and "
                    "subject-specific feedback."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ]

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        max_tokens=800,
        temperature=0.3
    )

    return response.choices[0].message.content


# ------------------------------------------
# Generate Suggestions
# ------------------------------------------
if submitted:

    if not uploaded_file:
        st.warning("Please upload a file first.")

    elif not user_input.strip():
        st.warning("Please enter your feedback request.")

    elif not image_uploaded and not extracted_text.strip():
        st.warning("The uploaded document has no readable text.")

    else:

        MAX_CHARS = 12000

        if not image_uploaded:

            content = extracted_text[:MAX_CHARS]

            if len(extracted_text) > MAX_CHARS:
                st.info(
                    "Only the first 12,000 characters "
                    "will be analyzed."
                )

            prompt = f"""
            Here is my academic work:

            {content}

            Please provide feedback about:
            {user_input}

            Give constructive suggestions.
            Use simple and clear language.
            """

            image_url = None

        else:

            prompt = f"""
            Analyze this image of my academic work.

            Provide suggestions related to:
            {user_input}

            Give clear and constructive feedback.
            """

            image_url = (
                f"data:{image_mime};base64,{base64_image}"
            )

        try:

            with st.spinner(
                "🤔 Analyzing your work..."
            ):

                feedback = get_ai_feedback(
                    prompt,
                    image_url
                )

            if feedback:

                st.session_state.messages.append(
                    {
                        "role": "user",
                        "content": user_input
                    }
                )

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": feedback
                    }
                )

                st.success(
                    "✅ Feedback generated successfully!"
                )

        except RateLimitError as e:

            error = str(e).lower()

            if "insufficient_quota" in error:
                st.error(
                    "OpenAI API quota or billing limit "
                    "reached. Check your API usage and billing."
                )
            else:
                st.warning(
                    "OpenAI request limit reached. "
                    "Please wait before submitting again."
                )

        except APIError as e:

            st.error(
                f"OpenAI API error: {e}"
            )

        except Exception as e:

            st.error(
                f"An unexpected error occurred: {e}"
            )


# ------------------------------------------
# Display Conversation
# ------------------------------------------
st.subheader("🗨️ Conversation (Latest First)")

for msg in reversed(st.session_state.messages):

    if msg["role"] == "user":

        st.markdown(
            f"**👩‍🎓 You:** {msg['content']}"
        )

    else:

        st.markdown(
            f"**🤖 Assistant:** {msg['content']}"
        )
