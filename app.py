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
HEADERS = ["保存日時", "食材", "設定", "レシピ名", "レシピ内容"]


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


def ensure_headers(worksheet):
    first_row = worksheet.row_values(1)
    if first_row != HEADERS:
        worksheet.clear()
        worksheet.append_row(HEADERS)


def save_favorite(ingredients, cooking_time, servings, cuisine, recipe_name, recipe_content):
    try:
        gc = get_sheets_client()
        sh = gc.open_by_key(get_secret("GOOGLE_SPREADSHEET_ID"))
        worksheet = sh.sheet1
        ensure_headers(worksheet)
        settings = f"{cooking_time} / {servings} / {cuisine}"
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        worksheet.append_row([now, ingredients, settings, recipe_name, recipe_content])
        return True
    except Exception as e:
        st.error(f"保存に失敗しました。\n\n詳細：{str(e)}")
        return False


def load_favorites():
    try:
        gc = get_sheets_client()
        sh = gc.open_by_key(get_secret("GOOGLE_SPREADSHEET_ID"))
        worksheet = sh.sheet1
        all_values = worksheet.get_all_values()
        if len(all_values) <= 1:
            return []
        headers = all_values[0]
        rows = []
        for i, row in enumerate(all_values[1:], start=2):
            row_dict = dict(zip(headers, row))
            row_dict["_row_index"] = i
            rows.append(row_dict)
        return rows
    except Exception as e:
        st.error(f"お気に入りの読み込みに失敗しました。\n\n詳細：{str(e)}")
        return []


def delete_favorite(row_index):
    try:
        gc = get_sheets_client()
        sh = gc.open_by_key(get_secret("GOOGLE_SPREADSHEET_ID"))
        worksheet = sh.sheet1
        worksheet.delete_rows(row_index)
        return True
    except Exception as e:
        st.error(f"削除に失敗しました。\n\n詳細：{str(e)}")
        return False


def parse_recipes(text):
    recipes = []
    sections = text.split("---")
    for section in sections:
        section = section.strip()
        if not section or "##" not in section:
            continue
        name = ""
        for line in section.split("\n"):
            if line.startswith("## "):
                name = line.replace("## ", "").strip()
                break
        if name:
            recipes.append({"name": name, "content": section})
    return recipes if recipes else [{"name": "レシピ", "content": text}]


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

料理初心者でもわかりやすい、丁寧な説明でお願いします。日本語で回答してください。レシピとレシピの間は必ず「---」で区切ってください。"""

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

        if "recipes" not in st.session_state:
            st.session_state.recipes = []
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
                        st.session_state.recipes = parse_recipes(result)
                    except ValueError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"エラーが発生しました。\n\n詳細：{str(e)}")

        if st.session_state.recipes:
            st.divider()
            st.success(f"{len(st.session_state.recipes)}つのレシピが見つかりました！")

            for i, recipe in enumerate(st.session_state.recipes):
                st.markdown(recipe["content"])
                if st.button(f"⭐ 「{recipe['name']}」をお気に入りに保存", key=f"save_{i}", use_container_width=True):
                    inputs = st.session_state.last_inputs
                    with st.spinner("保存しています..."):
                        success = save_favorite(
                            inputs["ingredients"],
                            inputs["cooking_time"],
                            inputs["servings"],
                            inputs["cuisine"],
                            recipe["name"],
                            recipe["content"],
                        )
                        if success:
                            st.success(f"「{recipe['name']}」をお気に入りに保存しました！")
                st.divider()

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
                        st.session_state.recipes = parse_recipes(result)
                        st.rerun()
                    except Exception as e:
                        st.error(f"エラーが発生しました。\n\n詳細：{str(e)}")

    with tab2:
        st.subheader("⭐ お気に入りレシピ一覧")
        if st.button("最新の状態に更新", use_container_width=True):
            st.rerun()

        with st.spinner("読み込んでいます..."):
            favorites = load_favorites()

        if not favorites:
            st.info("まだお気に入りがありません。レシピを提案してもらって ⭐ボタンを押してみましょう！")
        else:
            st.caption(f"保存済み：{len(favorites)}件")
            for fav in reversed(favorites):
                row_index = fav.get("_row_index")
                recipe_name = fav.get("レシピ名", "レシピ")
                with st.expander(f"⭐ {recipe_name}　｜　📅 {fav.get('保存日時', '')}"):
                    st.caption(f"食材：{fav.get('食材', '')}　｜　{fav.get('設定', '')}")
                    st.markdown(fav.get("レシピ内容", ""))
                    if st.button("🗑️ 削除する", key=f"delete_{row_index}"):
                        with st.spinner("削除しています..."):
                            if delete_favorite(row_index):
                                st.success("削除しました！")
                                st.rerun()


if __name__ == "__main__":
    main()
