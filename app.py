import streamlit as st
import anthropic
import os
import gspread
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_secret(key):
    try:
        return st.secrets[key]
    except Exception:
        return os.environ.get(key, "")


def get_sheets_client():
    creds = Credentials(
        token=None,
        refresh_token=get_secret("GOOGLE_REFRESH_TOKEN"),
        client_id=get_secret("GOOGLE_CLIENT_ID"),
        client_secret=get_secret("GOOGLE_CLIENT_SECRET"),
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return gspread.authorize(creds)


def save_favorite(ingredients, cooking_time, servings, cuisine, recipe_text):
    try:
        gc = get_sheets_client()
        sh = gc.open_by_key(get_secret("GOOGLE_SPREADSHEET_ID"))
        worksheet = sh.sheet1

        if not worksheet.get_all_values():
            worksheet.append_row(["保存日時", "食材", "設定", "レシピ内容"])

        settings = f"{cooking_time} / {servings} / {cuisine}"
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        worksheet.append_row([now, ingredients, settings, recipe_text])
        return True
    except Exception as e:
        st.error(f"保存に失敗しました。時間をおいて再度お試しください。\n\n詳細：{str(e)}")
        return False


def load_favorites():
    try:
        gc = get_sheets_client()
        sh = gc.open_by_key(get_secret("GOOGLE_SPREADSHEET_ID"))
        worksheet = sh.sheet1
        return worksheet.get_all_records()
    except Exception as e:
        st.error(f"お気に入りの読み込みに失敗しました。\n\n詳細：{str(e)}")
        return []


def get_recipes(ingredients, cooking_time, servings, cuisine):
    api_key = get_secret("ANTHROPIC_API_KEY")

    if not api_key:
        raise ValueError("APIキーが設定されていません。")

    client = anthropic.Anthropic(api_key=api_key)

    prompt = f"""以下の条件でレシピを3つ提案してください。

食材：{ingredients}
調理時間：{cooking_time}
人数：{servings}
料理ジャンル：{cuisine}

各レシピは以下の形式で書いてください：

## レシピ名（調理時間）

**必要な材料**
- 材料1
- 材料2

**作り方**
1. 手順1
2. 手順2

---

料理初心者でもわかりやすい、丁寧な説明でお願いします。日本語で回答してください。"""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text


def main():
    st.set_page_config(page_title="レシピ提案ツール", page_icon="🍳", layout="centered")
    st.title("🍳 レシピ提案ツール")
    st.write("冷蔵庫にある食材を入れるだけで、今日作れる料理を提案します！")

    tab1, tab2 = st.tabs(["🔍 レシピを探す", "⭐ お気に入り一覧"])

    with tab1:
        st.divider()

        ingredients = st.text_area(
            "食材を入力してください",
            placeholder="例：卵、玉ねぎ、鶏肉、醤油、みりん",
            height=100,
            help="カンマ（、）で区切って入力してください",
        )

        col1, col2, col3 = st.columns(3)
        with col1:
            cooking_time = st.selectbox("調理時間", ["15分以内", "30分以内", "1時間以内", "時間制限なし"])
        with col2:
            servings = st.selectbox("人数", ["1人", "2人", "3〜4人", "5人以上"])
        with col3:
            cuisine = st.selectbox("料理ジャンル", ["なんでも", "和食", "洋食", "中華", "イタリアン"])

        if "recipe_result" not in st.session_state:
            st.session_state.recipe_result = None
        if "last_inputs" not in st.session_state:
            st.session_state.last_inputs = {}

        if st.button("レシピを提案する", type="primary", use_container_width=True):
            if not ingredients.strip():
                st.error("食材を入力してください。例：卵、玉ねぎ、鶏肉")
            else:
                st.session_state.last_inputs = {
                    "ingredients": ingredients,
                    "cooking_time": cooking_time,
                    "servings": servings,
                    "cuisine": cuisine,
                }
                with st.spinner("レシピを考えています...しばらくお待ちください"):
                    try:
                        result = get_recipes(ingredients, cooking_time, servings, cuisine)
                        st.session_state.recipe_result = result
                    except ValueError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"エラーが発生しました。しばらくしてから再度お試しください。\n\n詳細：{str(e)}")

        if st.session_state.recipe_result:
            st.divider()
            st.success("レシピが見つかりました！")
            st.markdown(st.session_state.recipe_result)

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("別のレシピを提案する", use_container_width=True):
                    inputs = st.session_state.last_inputs
                    with st.spinner("別のレシピを考えています..."):
                        try:
                            result = get_recipes(
                                inputs["ingredients"],
                                inputs["cooking_time"],
                                inputs["servings"],
                                inputs["cuisine"],
                            )
                            st.session_state.recipe_result = result
                            st.rerun()
                        except Exception as e:
                            st.error(f"エラーが発生しました。\n\n詳細：{str(e)}")
            with col_b:
                if st.button("⭐ お気に入りに保存", use_container_width=True):
                    inputs = st.session_state.last_inputs
                    with st.spinner("保存しています..."):
                        success = save_favorite(
                            inputs["ingredients"],
                            inputs["cooking_time"],
                            inputs["servings"],
                            inputs["cuisine"],
                            st.session_state.recipe_result,
                        )
                        if success:
                            st.success("お気に入りに保存しました！")

    with tab2:
        st.subheader("⭐ お気に入りレシピ一覧")

        if st.button("最新の状態に更新", use_container_width=True):
            st.rerun()

        with st.spinner("読み込んでいます..."):
            favorites = load_favorites()

        if not favorites:
            st.info("まだお気に入りがありません。レシピを提案してもらって ⭐ボタンを押してみましょう！")
        else:
            for fav in reversed(favorites):
                with st.expander(f"📅 {fav.get('保存日時', '')}　食材：{fav.get('食材', '')[:20]}..."):
                    st.caption(f"設定：{fav.get('設定', '')}")
                    st.markdown(fav.get("レシピ内容", ""))


if __name__ == "__main__":
    main()
