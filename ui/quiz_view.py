import customtkinter as ctk
import theme
from core.quiz import generate_quiz_questions, get_score_rank
from ui.components import make_button


class QuizView(ctk.CTkFrame):
    def __init__(self, parent, currentUser=None, onReturnToCatalog=None):
        super().__init__(parent, fg_color=theme.COLORS["bg_window"])
        self.currentUser = currentUser
        self.onReturnToCatalog = onReturnToCatalog

        self.questionCountVar = ctk.StringVar(value="8 Questions")
        self.questions = []
        self.currentIndex = 0
        self.score = 0
        self.streak = 0
        self.bestStreak = 0
        self.answeredCurrent = False
        self.historyLog = []
        self.optionButtons = []

        self._build_start_screen()

    def _clear_screen(self):
        for child in self.winfo_children():
            child.destroy()

    # ------------------------------------------------------------------
    # Screen 1: Start Screen
    # ------------------------------------------------------------------
    def _build_start_screen(self):
        self._clear_screen()

        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            outer,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(expand=True, padx=40, pady=24, fill="x")

        ctk.CTkLabel(
            card,
            text="  KIOSK QUIZ SHOW  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["secondary_text"],
            corner_radius=999,
            height=26,
        ).pack(pady=(28, 10))

        ctk.CTkLabel(
            card,
            text="Dewey Library Quiz",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(pady=(0, 6))

        playerNote = (
            f"Playing as {self.currentUser['name']} ({self.currentUser['memberId']})"
            if self.currentUser
            else "Open to all kiosk visitors — no library card required!"
        )
        ctk.CTkLabel(
            card,
            text=(
                "Test your knowledge with questions generated live from this library's catalog,\n"
                "7-digit Book ID decoding challenges, and classic book & library trivia.\n\n"
                f"{playerNote}"
            ),
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            justify="center",
            wraplength=560,
        ).pack(pady=(0, 20), padx=24)

        pickerBox = ctk.CTkFrame(card, fg_color="transparent")
        pickerBox.pack(pady=(0, 20))

        ctk.CTkLabel(
            pickerBox,
            text="Quiz Length:",
            font=theme.get_font("small", "bold"),
            text_color=theme.COLORS["text_muted"],
        ).pack(side="left", padx=(0, 10))

        ctk.CTkSegmentedButton(
            pickerBox,
            values=["5 Questions", "8 Questions", "10 Questions"],
            variable=self.questionCountVar,
            selected_color=theme.COLORS["secondary_hover"],
            selected_hover_color=theme.COLORS["secondary"],
            unselected_color=theme.COLORS["bg_subtle"],
            unselected_hover_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["text_main"],
            font=theme.get_font("small", "bold"),
            height=34,
        ).pack(side="left")

        make_button(
            card,
            "Start Quiz Show",
            self.start_quiz,
            variant="primary",
            width=210,
            height=42,
        ).pack(pady=(0, 30))

    # ------------------------------------------------------------------
    # Screen 2: Active Question
    # ------------------------------------------------------------------
    def start_quiz(self):
        numMap = {"5 Questions": 5, "8 Questions": 8, "10 Questions": 10}
        count = numMap.get(self.questionCountVar.get(), 8)

        self.questions = generate_quiz_questions(numQuestions=count)
        self.currentIndex = 0
        self.score = 0
        self.streak = 0
        self.bestStreak = 0
        self.historyLog = []

        self._render_question()

    def _render_question(self):
        self._clear_screen()
        self.answeredCurrent = False
        self.optionButtons = []

        qData = self.questions[self.currentIndex]
        total = len(self.questions)

        # Top HUD
        hud = ctk.CTkFrame(self, fg_color="transparent")
        hud.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            hud,
            text=f"Question {self.currentIndex + 1} of {total}",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack(side="left")

        statsRight = ctk.CTkFrame(hud, fg_color="transparent")
        statsRight.pack(side="right")

        ctk.CTkLabel(
            statsRight,
            text=f"  Score: {self.score}  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["success_bg"],
            text_color=theme.COLORS["success"],
            corner_radius=999,
            height=26,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            statsRight,
            text=f"  Streak: {self.streak}  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["warning_bg"] if self.streak > 0 else theme.COLORS["bg_subtle"],
            text_color=theme.COLORS["warning"] if self.streak > 0 else theme.COLORS["text_muted"],
            corner_radius=999,
            height=26,
        ).pack(side="left")

        # Progress bar
        progress = ctk.CTkProgressBar(
            self,
            height=8,
            corner_radius=999,
            fg_color=theme.COLORS["bg_subtle"],
            progress_color=theme.COLORS["primary"],
        )
        progress.set((self.currentIndex + 1) / total)
        progress.pack(fill="x", pady=(0, 14))

        # Main question card
        card = ctk.CTkFrame(
            self,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        card.pack(fill="both", expand=True)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=22)

        ctk.CTkLabel(
            body,
            text=f"  {qData['category'].upper()}  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["secondary"],
            text_color=theme.COLORS["secondary_text"],
            corner_radius=999,
            height=24,
        ).pack(anchor="w", pady=(0, 10))

        ctk.CTkLabel(
            body,
            text=qData["prompt"],
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
            justify="left",
            wraplength=760,
        ).pack(fill="x", pady=(0, 18))

        # 4 answer buttons
        letters = ["A", "B", "C", "D"]
        for idx, choiceText in enumerate(qData["choices"]):
            btn = ctk.CTkButton(
                body,
                text=f"  {letters[idx]}.   {choiceText}",
                anchor="w",
                height=44,
                fg_color=theme.COLORS["bg_window"],
                hover_color=theme.COLORS["secondary"],
                text_color=theme.COLORS["text_main"],
                border_color=theme.COLORS["border"],
                border_width=theme.LAYOUT["border_width"],
                corner_radius=theme.LAYOUT["corner_radius"],
                font=theme.get_font("body", "bold"),
                command=lambda c=choiceText: self._select_answer(c),
            )
            btn.pack(fill="x", pady=5)
            self.optionButtons.append((btn, choiceText))

        # Feedback box (filled after selection)
        self.feedbackFrame = ctk.CTkFrame(
            body,
            fg_color="transparent",
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        self.feedbackFrame.pack(fill="x", pady=(14, 0))

        self.feedbackLabel = ctk.CTkLabel(
            self.feedbackFrame,
            text="",
            font=theme.get_font("body", "bold"),
            anchor="w",
            justify="left",
            wraplength=720,
        )
        self.feedbackLabel.pack(fill="x", padx=12, pady=(8, 8))

        # Footer row
        footer = ctk.CTkFrame(card, fg_color="transparent")
        footer.pack(fill="x", padx=26, pady=(0, 18))

        make_button(
            footer,
            "Restart",
            self._build_start_screen,
            variant="outline",
            width=100,
            height=36,
        ).pack(side="left")

        nextLabel = "See Final Score →" if self.currentIndex == total - 1 else "Next Question →"
        self.nextBtn = make_button(
            footer,
            nextLabel,
            self._advance_question,
            variant="primary",
            width=170,
            height=36,
        )
        self.nextBtn.configure(state="disabled")
        self.nextBtn.pack(side="right")

    def _select_answer(self, chosenText):
        if self.answeredCurrent:
            return
        self.answeredCurrent = True

        qData = self.questions[self.currentIndex]
        correctAnswer = qData["answer"]
        isCorrect = chosenText == correctAnswer

        if isCorrect:
            self.score += 1
            self.streak += 1
            self.bestStreak = max(self.bestStreak, self.streak)
        else:
            self.streak = 0

        self.historyLog.append(
            {
                "prompt": qData["prompt"],
                "chosen": chosenText,
                "answer": correctAnswer,
                "isCorrect": isCorrect,
            }
        )

        for btn, choiceText in self.optionButtons:
            btn.configure(state="disabled")
            if choiceText == correctAnswer:
                btn.configure(
                    fg_color=theme.COLORS["success_bg"],
                    border_color=theme.COLORS["success"],
                    text_color=theme.COLORS["success"],
                    text_color_disabled=theme.COLORS["success"],
                )
            elif choiceText == chosenText and not isCorrect:
                btn.configure(
                    fg_color=theme.COLORS["danger_bg"],
                    border_color=theme.COLORS["danger"],
                    text_color=theme.COLORS["danger"],
                    text_color_disabled=theme.COLORS["danger"],
                )

        if isCorrect:
            self.feedbackFrame.configure(
                fg_color=theme.COLORS["success_bg"],
                border_color=theme.COLORS["success"],
                border_width=1,
            )
            self.feedbackLabel.configure(
                text=f"Correct!  {qData['explanation']}",
                text_color=theme.COLORS["success"],
            )
        else:
            self.feedbackFrame.configure(
                fg_color=theme.COLORS["danger_bg"],
                border_color=theme.COLORS["danger"],
                border_width=1,
            )
            self.feedbackLabel.configure(
                text=f"Not quite — the answer is '{correctAnswer}'.  {qData['explanation']}",
                text_color=theme.COLORS["danger"],
            )

        self.nextBtn.configure(state="normal")

    def _advance_question(self):
        if self.currentIndex + 1 < len(self.questions):
            self.currentIndex += 1
            self._render_question()
        else:
            self._render_summary()

    # ------------------------------------------------------------------
    # Screen 3: Final Score Summary
    # ------------------------------------------------------------------
    def _render_summary(self):
        self._clear_screen()

        total = len(self.questions)
        pct = int(round((self.score / total) * 100)) if total else 0
        rankTitle, rankMessage = get_score_rank(self.score, total)

        scroll = ctk.CTkScrollableFrame(self, fg_color=theme.COLORS["bg_window"])
        scroll.pack(fill="both", expand=True)

        # Score banner card
        heroCard = ctk.CTkFrame(
            scroll,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        heroCard.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            heroCard,
            text="  QUIZ COMPLETE  ",
            font=theme.get_font("small", "bold"),
            fg_color=theme.COLORS["success_bg"] if pct >= 60 else theme.COLORS["warning_bg"],
            text_color=theme.COLORS["success"] if pct >= 60 else theme.COLORS["warning"],
            corner_radius=999,
            height=26,
        ).pack(pady=(22, 8))

        ctk.CTkLabel(
            heroCard,
            text=f"{self.score} / {total}   ({pct}%)",
            font=theme.get_font("title", "bold"),
            text_color=theme.COLORS["text_main"],
        ).pack()

        ctk.CTkLabel(
            heroCard,
            text=f"Rank Earned: {rankTitle}",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["accent"],
        ).pack(pady=(4, 4))

        ctk.CTkLabel(
            heroCard,
            text=f"{rankMessage}\nBest Streak: {self.bestStreak} in a row",
            font=theme.get_font("body"),
            text_color=theme.COLORS["text_muted"],
            justify="center",
        ).pack(pady=(0, 18))

        btnRow = ctk.CTkFrame(heroCard, fg_color="transparent")
        btnRow.pack(pady=(0, 22))

        make_button(
            btnRow,
            "Play Again",
            self.start_quiz,
            variant="primary",
            width=145,
            height=38,
        ).pack(side="left", padx=6)

        make_button(
            btnRow,
            "Change Length",
            self._build_start_screen,
            variant="secondary",
            width=145,
            height=38,
        ).pack(side="left", padx=6)

        if self.onReturnToCatalog:
            make_button(
                btnRow,
                "Back to Catalog",
                self.onReturnToCatalog,
                variant="outline",
                width=145,
                height=38,
            ).pack(side="left", padx=6)

        # Answer recap card
        recapCard = ctk.CTkFrame(
            scroll,
            fg_color=theme.COLORS["bg_surface"],
            border_color=theme.COLORS["border"],
            border_width=theme.LAYOUT["border_width"],
            corner_radius=theme.LAYOUT["corner_radius"],
        )
        recapCard.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(
            recapCard,
            text="Answer Recap",
            font=theme.get_font("heading", "bold"),
            text_color=theme.COLORS["text_main"],
            anchor="w",
        ).pack(fill="x", padx=20, pady=(16, 10))

        for idx, item in enumerate(self.historyLog, start=1):
            rowBg = theme.COLORS["bg_surface"] if idx % 2 == 1 else theme.COLORS["bg_subtle"]
            row = ctk.CTkFrame(recapCard, fg_color=rowBg, corner_radius=8)
            row.pack(fill="x", padx=14, pady=3)

            badgeBg = theme.COLORS["success_bg"] if item["isCorrect"] else theme.COLORS["danger_bg"]
            badgeFg = theme.COLORS["success"] if item["isCorrect"] else theme.COLORS["danger"]
            badgeText = "  ✓  " if item["isCorrect"] else "  ✕  "

            ctk.CTkLabel(
                row,
                text=badgeText,
                font=theme.get_font("body", "bold"),
                fg_color=badgeBg,
                text_color=badgeFg,
                corner_radius=999,
                height=26,
            ).pack(side="left", padx=(10, 12), pady=10)

            detailText = f"Q{idx}. {item['prompt']}\n"
            if item["isCorrect"]:
                detailText += f"Your answer: {item['chosen']}"
            else:
                detailText += f"Your answer: {item['chosen']}   •   Correct answer: {item['answer']}"

            ctk.CTkLabel(
                row,
                text=detailText,
                font=theme.get_font("small", "bold"),
                text_color=theme.COLORS["text_main"],
                anchor="w",
                justify="left",
                wraplength=680,
            ).pack(side="left", fill="x", expand=True, padx=(0, 12), pady=8)

        ctk.CTkFrame(recapCard, height=10, fg_color="transparent").pack()