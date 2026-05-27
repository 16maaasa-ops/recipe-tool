import streamlit as st
import anthropic
import os
from dotenv import load_dotenv

load_dotenv()


def get_recipes(ingredients, cooking_time, servings, cuisine):
    try:
        api_key = st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    if not api_key:
        raise ValueError("APIキーが設定されていません。.envファイルにANTHROPIC_API_KEYを設定してください。")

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
        messages=[{"role": "user", "content": prompt}]
    )

    return message.content[0].text


def main():
    st.set_page_config(page_title="レシピ提案ツール", page_icon="🍳", layout="centered")
    st.title("🍳 レシピ提案ツール")
    st.write("冷蔵庫にある食材を入れるだけで、今日作れる料理を提案します！")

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
                    st.session_state.recipe_result = result
                    st.rerun()
                except Exception as e:
                    st.error(f"エラーが発生しました。\n\n詳細：{str(e)}")


if __name__ == "__main__":
    main()
