from __future__ import annotations

import csv
import io
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st


APP_TITLE = "미래의 나에게 보내는 기록"
SAMPLE_RECORD = """오늘은 일이 많지는 않았지만 마음은 조금 복잡했다. 해야 할 공부가 있는데 집중이 잘 되지 않았다.
그래도 기록을 남기고 잠깐 산책을 한 것은 잘한 일이다. 건강은 조금 피곤했고, 커피를 줄이고 싶다는 생각을 했다.
돈은 불필요한 소비를 줄이고 싶다. 인간관계에서는 큰 문제는 없었지만 내 마음을 더 솔직하게 표현하고 싶었다.
내일은 짧게라도 공부하고, 몸을 움직이고, 오늘보다 조금 더 미루지 않는 하루를 보내고 싶다."""

GUIDING_QUESTIONS = [
    "오늘 가장 기억에 남는 일은 무엇인가요?",
    "오늘 나를 가장 힘들게 한 것은 무엇인가요?",
    "오늘 조금이라도 잘한 일은 무엇인가요?",
    "오늘의 감정을 한 단어로 표현하면 무엇인가요?",
    "오늘 배운 점은 무엇인가요?",
    "오늘 다시 한다면 다르게 하고 싶은 것은 무엇인가요?",
    "내일은 무엇 하나만 실천하면 좋을까요?",
    "미래의 내가 오늘의 나에게 고맙다고 말할 부분은 무엇인가요?",
]

FEELINGS = [
    "차분함",
    "복잡함",
    "뿌듯함",
    "불안함",
    "피곤함",
    "감사함",
    "답답함",
    "기대감",
]

STOPWORDS = {
    "오늘",
    "내일",
    "그리고",
    "그래도",
    "하지만",
    "너무",
    "조금",
    "정말",
    "있는",
    "없는",
    "하고",
    "했다",
    "싶다",
    "것은",
    "것이",
    "나를",
    "마음",
}


def find_logo_file() -> Path | None:
    """프로젝트 폴더에서 logo, brand, icon 이름을 가진 이미지 파일을 찾습니다."""
    image_extensions = {".png", ".jpg", ".jpeg", ".webp"}
    keywords = ("logo", "로고", "brand", "icon")
    for folder in [Path("."), Path("assets")]:
        if not folder.exists():
            continue
        for file_path in folder.iterdir():
            lower_name = file_path.name.lower()
            if file_path.suffix.lower() in image_extensions and any(word in lower_name for word in keywords):
                return file_path
    return None


def load_sample_record() -> str:
    return SAMPLE_RECORD


def read_uploaded_text_file(uploaded_file) -> str:
    try:
        return uploaded_file.getvalue().decode("utf-8")
    except UnicodeDecodeError:
        try:
            return uploaded_file.getvalue().decode("cp949")
        except UnicodeDecodeError:
            st.warning("파일 인코딩을 읽기 어려워요. UTF-8 또는 CP949 텍스트 파일로 다시 저장해 주세요.")
    except Exception as exc:
        st.warning(f"텍스트 파일을 읽는 중 문제가 생겼어요: {exc}")
    return ""


def read_uploaded_csv_file(uploaded_file) -> pd.DataFrame:
    try:
        return pd.read_csv(uploaded_file)
    except UnicodeDecodeError:
        uploaded_file.seek(0)
        return pd.read_csv(uploaded_file, encoding="cp949")
    except Exception as exc:
        st.warning(f"CSV 파일을 읽는 중 문제가 생겼어요: {exc}")
    return pd.DataFrame()


def extract_simple_keywords(text: str, limit: int = 8) -> list[str]:
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", text)
    filtered = [word for word in words if word not in STOPWORDS]
    return [word for word, _ in Counter(filtered).most_common(limit)]


def create_self_check_summary(scores: dict[str, int], memos: dict[str, str]) -> tuple[str, list[str], list[str]]:
    low_items = [name for name, score in scores.items() if score <= 2]
    high_items = [name for name, score in scores.items() if score >= 4]

    lines = []
    for name, score in scores.items():
        memo = memos.get(name, "").strip()
        memo_part = f" 메모: {memo}" if memo else ""
        lines.append(f"- {name}: {score}/5.{memo_part}")

    if low_items:
        lines.append(f"\n오늘은 {', '.join(low_items)} 영역을 부드럽게 돌보면 좋겠습니다.")
    if high_items:
        lines.append(f"{', '.join(high_items)} 영역에서는 이미 버티고 쌓아 올린 힘이 보입니다.")

    return "\n".join(lines), low_items, high_items


def analyze_uploaded_records(df: pd.DataFrame) -> str:
    if df.empty:
        return "CSV 데이터가 아직 없습니다."

    text_columns = [col for col in df.columns if df[col].dtype == "object"]
    joined_text = " ".join(df[col].dropna().astype(str).str.cat(sep=" ") for col in text_columns)
    keywords = extract_simple_keywords(joined_text, 10)
    numeric_columns = df.select_dtypes(include="number").columns.tolist()

    lines = [f"- 읽은 기록 수: {len(df)}개"]
    if keywords:
        lines.append(f"- 자주 보인 단어: {', '.join(keywords)}")
    if numeric_columns:
        averages = [f"{col} {df[col].mean():.1f}" for col in numeric_columns]
        lines.append(f"- 숫자 항목 평균: {', '.join(averages)}")
    if not keywords and not numeric_columns:
        lines.append("- 반복 패턴을 보려면 기록 문장이나 점수 열이 있는 CSV를 넣어 주세요.")
    return "\n".join(lines)


def sentence_or_placeholder(value: str, fallback: str) -> str:
    clean_value = value.strip()
    return clean_value if clean_value else fallback


def build_action_plans(low_items: list[str], wish: str, learned: str) -> list[str]:
    plans = []
    if "건강" in low_items:
        plans.append("물 한 잔을 먼저 마시고 10분만 몸을 움직이기")
    if "공부" in low_items:
        plans.append("가장 작은 공부 단위 하나를 정해 25분만 집중하기")
    if "돈" in low_items:
        plans.append("내일 쓰기 전에 꼭 필요한 지출인지 한 번 멈춰 보기")
    if "인간관계" in low_items:
        plans.append("고마웠던 사람 한 명에게 짧게 마음을 표현하기")
    if "소비" in low_items:
        plans.append("충동구매 대신 장바구니에만 넣고 하루 기다리기")

    if wish.strip():
        plans.append(f"내일 꼭 하고 싶은 일: {wish.strip()}")
    if learned.strip():
        plans.append(f"오늘 배운 점을 한 문장으로 다시 읽기: {learned.strip()}")

    default_plans = [
        "잠들기 전 3줄로 오늘을 정리하기",
        "아침에 오늘 가장 중요한 일 하나를 먼저 적기",
        "완벽하지 않아도 시작한 일을 10분만 이어가기",
    ]
    for plan in default_plans:
        if len(plans) >= 3:
            break
        plans.append(plan)
    return plans[:3]


def generate_reflection_result(inputs: dict, scores: dict[str, int], memos: dict[str, str]) -> str:
    record_text = inputs["record_text"].strip()
    keywords = extract_simple_keywords(record_text)
    score_summary, low_items, high_items = create_self_check_summary(scores, memos)
    action_plans = build_action_plans(low_items, inputs["wish"], inputs["learned"])

    memorable = sentence_or_placeholder(inputs["memorable"], "오늘을 지나오며 마음에 남은 장면이 있었습니다.")
    emotion = sentence_or_placeholder(inputs["emotion"], inputs["selected_emotion"])
    condition = sentence_or_placeholder(inputs["condition"], f"컨디션 점수는 {inputs['condition_score']}/5입니다.")
    concern = sentence_or_placeholder(inputs["concern"], "말로 정리되지 않은 생각도 천천히 다뤄 볼 수 있습니다.")
    thanks = sentence_or_placeholder(inputs["thanks"], "오늘을 버틴 나에게 고맙다고 말해 주고 싶습니다.")

    if low_items:
        tone_line = f"특히 {', '.join(low_items)} 영역은 더 다정하게 챙길 필요가 있어 보입니다."
    elif high_items:
        tone_line = f"{', '.join(high_items)} 영역에서 안정감과 힘이 잘 드러났습니다."
    else:
        tone_line = "오늘의 여러 영역이 크게 치우치지 않고 균형을 찾고 있습니다."

    keyword_line = ", ".join(keywords) if keywords else "아직 키워드를 뽑기에는 기록이 짧습니다."

    return f"""# {inputs['record_date']} 기록 정리

## 오늘의 하루 회고문
오늘의 가장 선명한 장면은 "{memorable}"입니다. 감정은 "{emotion}"에 가까웠고, 몸과 마음의 상태는 "{condition}"로 정리할 수 있습니다. {concern} 그럼에도 오늘 한 일과 느낀 것을 이렇게 남긴 것 자체가 내일의 나에게 도착할 작은 단서가 됩니다.

## 마음 상태 요약
- 주요 감정: {emotion}
- 컨디션: {condition}
- 자주 보인 단어: {keyword_line}
- 정리 문장: {tone_line}

## 오늘의 자기진단 요약
{score_summary}

## 오늘의 통찰 키워드
{", ".join(keywords[:5]) if keywords else "기록, 감정, 회고"}

## 오늘 배운 점
{sentence_or_placeholder(inputs["learned"], "오늘의 경험은 작게라도 나를 이해하는 자료가 되었습니다.")}

## 오늘의 반성 또는 개선점
{sentence_or_placeholder(inputs["regret"], "내일은 무리하게 바꾸기보다 한 가지 행동을 작게 고쳐 보는 것이 좋겠습니다.")}

## 내일 행동계획 3가지
1. {action_plans[0]}
2. {action_plans[1]}
3. {action_plans[2]}

## 내일 조심해야 할 것
{sentence_or_placeholder(inputs["caution"], "지친 상태에서 모든 것을 한 번에 해결하려고 하지 않기")}

## 미래의 나에게 보내는 메시지
{sentence_or_placeholder(inputs["future_message"], thanks)}

## 전체 기록 정리본
{record_text if record_text else "아직 긴 기록이 입력되지 않았습니다. 오늘 있었던 일과 감정을 조금 더 적어 보세요."}
"""


def create_download_filename(record_date: date) -> str:
    return f"future_self_record_{record_date.strftime('%Y%m%d')}.md"


def create_text_download_filename(record_date: date) -> str:
    return f"future_self_record_{record_date.strftime('%Y%m%d')}.txt"


def create_scores_csv(scores: dict[str, int], memos: dict[str, str]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["항목", "점수", "메모"])
    for name, score in scores.items():
        writer.writerow([name, score, memos.get(name, "")])
    return buffer.getvalue().encode("utf-8-sig")


def initialize_state() -> None:
    defaults = {
        "record_text": "",
        "memorable": "",
        "emotion": "",
        "condition": "",
        "concern": "",
        "thanks": "",
        "learned": "",
        "regret": "",
        "wish": "",
        "caution": "",
        "future_message": "",
        "generated_result": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def apply_sample_record() -> None:
    st.session_state.record_text = load_sample_record()
    st.session_state.memorable = "산책을 하며 마음을 잠깐 정리한 순간"
    st.session_state.emotion = "복잡하지만 조금은 차분함"
    st.session_state.condition = "조금 피곤하지만 움직일 힘은 남아 있음"
    st.session_state.concern = "공부를 미루는 습관과 불필요한 소비"
    st.session_state.thanks = "기록을 포기하지 않고 남긴 점"
    st.session_state.learned = "완벽하지 않아도 짧게 시작하면 흐름이 생긴다"
    st.session_state.regret = "집중이 흐트러질 때 바로 환경을 바꾸지 못한 점"
    st.session_state.wish = "25분 공부하고 10분 산책하기"
    st.session_state.caution = "피곤할 때 충동적으로 소비하지 않기"
    st.session_state.future_message = "오늘의 너는 완벽하지 않았지만, 멈추지 않고 다음 장면을 준비했다."


def render_sidebar() -> tuple[pd.DataFrame, str]:
    logo_file = find_logo_file()
    if logo_file:
        st.sidebar.image(str(logo_file), use_container_width=True)

    st.sidebar.header("사용 방법")
    st.sidebar.markdown(
        "1. 미래의 내가 돌아봤을 때 도움이 될 오늘의 기록을 입력하세요.\n"
        "2. 오늘의 감정, 컨디션, 자기진단 점수를 함께 남기세요.\n"
        "3. 결과 생성 버튼을 누른 뒤 완성본을 확인하고 다운로드하세요."
    )

    st.sidebar.info(
        "민감한 개인정보는 입력하지 않는 편이 좋습니다. 이 앱은 의료, 심리상담, 법률 판단을 대신하지 않습니다."
    )
    if st.sidebar.button("샘플 기록 불러오기", use_container_width=True):
        apply_sample_record()
        st.rerun()

    text_file = st.sidebar.file_uploader("TXT/MD 기록 불러오기", type=["txt", "md"])
    loaded_text = ""
    if text_file:
        loaded_text = read_uploaded_text_file(text_file)
        if loaded_text:
            st.sidebar.success("텍스트 파일을 읽었습니다. 아래 버튼으로 입력창에 넣을 수 있어요.")
            if st.sidebar.button("파일 내용을 기록창에 넣기", use_container_width=True):
                st.session_state.record_text = loaded_text
                st.rerun()

    csv_file = st.sidebar.file_uploader("CSV 기록 미리보기", type=["csv"])
    csv_df = read_uploaded_csv_file(csv_file) if csv_file else pd.DataFrame()
    return csv_df, loaded_text


def render_record_inputs() -> dict:
    st.subheader("오늘 기록")
    st.caption("이 앱은 단순한 일기장이 아니라, 미래의 내가 오늘의 나를 이해하고 다시 힘을 얻도록 돕는 기록을 만드는 곳입니다.")
    col_date, col_emotion, col_condition = st.columns([1.1, 1, 1])
    with col_date:
        record_date = st.date_input("기록 날짜", value=date.today())
    with col_emotion:
        selected_emotion = st.selectbox("오늘의 감정", FEELINGS, index=1)
    with col_condition:
        condition_score = st.slider("컨디션 점수", 1, 5, 3)

    record_text = st.text_area(
        "미래의 내가 돌아봤을 때 도움이 될 오늘의 기록",
        key="record_text",
        height=230,
        placeholder="예: 오늘 있었던 일, 왜 힘들었는지, 무엇을 배웠는지, 미래의 내가 기억했으면 하는 단서를 적어 주세요.",
    )

    with st.expander("회고 질문 보기", expanded=True):
        for question in GUIDING_QUESTIONS:
            st.markdown(f"- {question}")

    st.subheader("미래의 나를 위한 핵심 정리")
    st.caption("나중에 다시 읽었을 때 도움이 되도록, 오늘의 장면과 이유, 내일의 작은 행동을 짧게 남겨 보세요.")
    col_left, col_right = st.columns(2)
    with col_left:
        memorable = st.text_input(
            "미래의 내가 기억했으면 하는 장면",
            key="memorable",
            placeholder="예: 퇴근길에 잠깐 산책하며 마음이 풀린 순간",
        )
        emotion = st.text_input(
            "그때 느낀 감정과 이유",
            key="emotion",
            placeholder="예: 불안했지만, 할 일을 정리하니 조금 가벼워졌다",
        )
        condition = st.text_input(
            "몸과 마음 상태",
            key="condition",
            placeholder="예: 잠이 부족해서 피곤했지만 오후에는 조금 회복됐다",
        )
        concern = st.text_input(
            "지금 나를 붙잡는 고민",
            key="concern",
            placeholder="예: 공부를 미루는 습관과 돈을 충동적으로 쓰는 것",
        )
        thanks = st.text_input(
            "오늘의 나에게 고마운 점",
            key="thanks",
            placeholder="예: 완벽하지 않아도 기록을 남긴 점",
        )
    with col_right:
        learned = st.text_input(
            "오늘 배운 점",
            key="learned",
            placeholder="예: 작은 시작이라도 하면 마음이 덜 무거워진다",
        )
        regret = st.text_input(
            "다음에는 다르게 해보고 싶은 점",
            key="regret",
            placeholder="예: 피곤할 때 바로 휴대폰을 보기보다 10분 쉬기",
        )
        wish = st.text_input(
            "내일의 가장 작은 실행",
            key="wish",
            placeholder="예: 25분 공부하고 10분 산책하기",
        )
        caution = st.text_input(
            "내일의 나에게 미리 알려줄 조심할 점",
            key="caution",
            placeholder="예: 피곤할수록 충동구매를 조심하기",
        )
        future_message = st.text_input(
            "미래의 나에게 남길 한 문장",
            key="future_message",
            placeholder="예: 오늘의 너는 느렸지만 멈추지는 않았다",
        )

    return {
        "record_date": record_date,
        "selected_emotion": selected_emotion,
        "condition_score": condition_score,
        "record_text": record_text,
        "memorable": memorable,
        "emotion": emotion,
        "condition": condition,
        "concern": concern,
        "thanks": thanks,
        "learned": learned,
        "regret": regret,
        "wish": wish,
        "caution": caution,
        "future_message": future_message,
    }


def render_self_check() -> tuple[dict[str, int], dict[str, str]]:
    st.subheader("자기진단")
    st.caption("각 항목마다 1점은 낮음, 5점은 좋음입니다.")
    categories = ["돈", "공부", "건강", "인간관계", "소비"]
    scores = {}
    memos = {}
    columns = st.columns(len(categories))
    for index, category in enumerate(categories):
        with columns[index]:
            scores[category] = st.slider(category, 1, 5, 3, key=f"score_{category}")
            memos[category] = st.text_input("메모", key=f"memo_{category}", label_visibility="collapsed")
    return scores, memos


def render_csv_preview(csv_df: pd.DataFrame) -> None:
    if csv_df.empty:
        return

    st.subheader("CSV 기록 미리보기")
    st.dataframe(csv_df.head(20), use_container_width=True)
    st.markdown(analyze_uploaded_records(csv_df))

    numeric_columns = csv_df.select_dtypes(include="number").columns.tolist()
    if numeric_columns:
        st.line_chart(csv_df[numeric_columns])


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="📝", layout="wide")
    initialize_state()

    csv_df, _ = render_sidebar()

    st.title(APP_TITLE)
    st.write("미래의 내가 돌아봤을 때 나에게 도움이 되는 오늘의 기록을 남기고, 다시 읽기 쉬운 하루 회고문으로 정리합니다.")

    with st.container():
        st.markdown(
            "오늘의 기록은 미래의 내가 나를 이해하는 단서가 됩니다. 민감한 개인정보는 적지 않는 것을 권장하며, 감정이 매우 힘들거나 위험하다고 느껴지면 주변 사람이나 전문가에게 도움을 요청하세요."
        )

    inputs = render_record_inputs()
    scores, memos = render_self_check()

    missing_items = []
    if not inputs["record_text"].strip():
        missing_items.append("오늘 기록")
    if not inputs["memorable"].strip():
        missing_items.append("기억나는 장면")
    if not inputs["future_message"].strip():
        missing_items.append("미래의 나에게 남길 한 문장")

    if missing_items:
        st.warning(f"더 좋은 결과를 위해 {', '.join(missing_items)}을 입력해 주세요. 그래도 샘플 문장으로 결과를 만들 수 있습니다.")

    if st.button("결과 생성", type="primary", use_container_width=True):
        st.session_state.generated_result = generate_reflection_result(inputs, scores, memos)

    if st.session_state.generated_result:
        st.subheader("결과 미리보기")
        st.text_area("복사하기 쉬운 결과", st.session_state.generated_result, height=420)
        st.download_button(
            "Markdown 다운로드",
            data=st.session_state.generated_result.encode("utf-8-sig"),
            file_name=create_download_filename(inputs["record_date"]),
            mime="text/markdown",
            use_container_width=True,
        )
        st.download_button(
            "완성본 TXT 다운로드",
            data=st.session_state.generated_result.encode("utf-8-sig"),
            file_name=create_text_download_filename(inputs["record_date"]),
            mime="text/plain",
            use_container_width=True,
        )
        st.download_button(
            "자기진단 CSV 다운로드",
            data=create_scores_csv(scores, memos),
            file_name=f"self_check_{inputs['record_date'].strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    render_csv_preview(csv_df)

    with st.expander("나중에 추가하면 좋은 기능"):
        st.markdown(
            "- 여러 날 기록을 저장하고 추세를 보는 기능\n"
            "- 비밀번호나 로컬 저장소를 이용한 개인 기록 보관\n"
            "- 감정 단어 사전 확장\n"
            "- 앱 규모가 커지면 `app.py`를 여러 파일로 나누는 구조"
        )


if __name__ == "__main__":
    main()
