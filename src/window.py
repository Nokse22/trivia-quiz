# window.py
#
# Copyright 2023 Nokse
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

from gi.repository import Adw
from gi.repository import Gtk
from gi.repository import GObject
from gi.repository import Gio
from gi.repository import GLib

import requests
import json
import html
import random
import threading
from locale import gettext as _

from .question import Question
from .backend import OpenTriviaDB


def _set_choices(row, choices):
    """Keep API values separate from the translated labels in a combo row."""
    values, labels = zip(*choices)
    row.set_model(Gtk.StringList.new(labels))
    return values


@Gtk.Template(resource_path='/io/github/nokse22/trivia-quiz/window.ui')
class TriviaWindow(Adw.ApplicationWindow):
    __gtype_name__ = 'TriviaQuizWindow'

    difficulty_row = Gtk.Template.Child()
    category_row = Gtk.Template.Child()
    type_row = Gtk.Template.Child()
    home_button = Gtk.Template.Child()

    stack = Gtk.Template.Child()

    # start_button = Gtk.Template.Child()
    start_button_stack = Gtk.Template.Child()
    retry_button_stack = Gtk.Template.Child()
    reset_button_stack = Gtk.Template.Child()

    category_label = Gtk.Template.Child()
    difficulty_label = Gtk.Template.Child()
    question_label = Gtk.Template.Child()

    answers_stack = Gtk.Template.Child()

    answer_1 = Gtk.Template.Child()
    answer_2 = Gtk.Template.Child()
    answer_3 = Gtk.Template.Child()
    answer_4 = Gtk.Template.Child()

    true_button = Gtk.Template.Child()
    false_button = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.difficulties = _set_choices(self.difficulty_row, [
            (None, _('Any Difficulty')),
            ('easy', _('Easy')),
            ('medium', _('Medium')),
            ('hard', _('Hard')),
        ])
        self.types = _set_choices(self.type_row, [
            (None, _('Any Type')),
            ('multiple', _('Multiple Choice')),
            ('boolean', _('True or False')),
        ])
        self.categories = _set_choices(self.category_row, [
            (None, _('Any Category')),
            (9, _('General Knowledge')),
            (10, _('Entertainment: Books')),
            (11, _('Entertainment: Film')),
            (12, _('Entertainment: Music')),
            (13, _('Entertainment: Musicals & Theatres')),
            (14, _('Entertainment: Television')),
            (15, _('Entertainment: Video Games')),
            (16, _('Entertainment: Board Games')),
            (17, _('Science & Nature')),
            (18, _('Science: Computers')),
            (19, _('Science: Mathematics')),
            (20, _('Mythology')),
            (21, _('Sports')),
            (22, _('Geography')),
            (23, _('History')),
            (24, _('Politics')),
            (25, _('Art')),
            (26, _('Celebrities')),
            (27, _('Animals')),
            (28, _('Vehicles')),
            (29, _('Entertainment: Comics')),
            (30, _('Science: Gadgets')),
            (31, _('Entertainment: Japanese Anime & Manga')),
            (32, _('Entertainment: Cartoon & Animations')),
        ])

        self.multiple_buttons = [
            self.answer_1, self.answer_2, self.answer_3, self.answer_4]
        self.true_false_buttons = [self.true_button, self.false_button]

        self.correct_button = None

        self.selected_difficulty = None
        self.selected_category = None
        self.selected_type = None
        self.amount = 5

        self.empty_token = False
        self.no_connection = False

        self.open_trivia_db = OpenTriviaDB()

        self.open_trivia_db.connect(
            "connection-error", self.on_connection_error)
        self.open_trivia_db.connect(
            "no-results", self.on_no_results)
        self.open_trivia_db.connect(
            "invalid-parameter", self.on_invalid_parameter)
        self.open_trivia_db.connect(
            "token-empty", self.on_token_empty)
        self.open_trivia_db.connect(
            "questions-retrieved", self.on_got_questions)
        self.open_trivia_db.connect(
            "token-reset", self.remove_spinners)
        self.open_trivia_db.connect(
            "rate-limit", self.on_rate_limit)

        self.has_responded = False

    def on_invalid_parameter(self, *args):
        print("invalid parameter")

    def on_token_empty(self, *args):
        print("token empty")
        self.empty_token = True
        self.remove_spinners()
        if self.stack.get_visible_child_name() != "question_page":
            self.stack.set_visible_child_name("empty_token_page")
            self.home_button.set_sensitive(True)

    def on_rate_limit(self, *args):
        self.open_trivia_db.get_new_trivia_questions_with_delay(
            self.amount,
            self.selected_category,
            self.selected_difficulty,
            self.selected_type
        )

    def on_connection_error(self, *args):
        print("Connection error")
        self.no_connection = True
        self.remove_spinners()
        if self.stack.get_visible_child_name() != "question_page":
            self.stack.set_visible_child_name("connection_error_page")
            self.home_button.set_sensitive(True)

    def on_no_results(self, *args):
        print("Results error")
        self.stack.set_visible_child_name("no_results_page")

    def remove_spinners(self, *args):
        self.start_button_stack.set_visible_child_name("label")
        self.retry_button_stack.set_visible_child_name("label")
        self.reset_button_stack.set_visible_child_name("label")

    def show_question(self):
        for button in self.multiple_buttons:
            button.set_css_classes([])
        for button in self.true_false_buttons:
            button.set_css_classes([])

        try:
            question = self.open_trivia_db.questions[0]
        except Exception:
            return

        self.category_label.set_label(_(question.category))
        self.difficulty_label.set_label(_(question.difficulty.capitalize()))

        self.question_label.set_label(question.question_text)

        possible_answers = question.incorrect_answers + [question.correct_answer]
        random.shuffle(possible_answers)

        if question.question_type == "multiple":
            self.answers_stack.set_visible_child_name("multiple_choice_answers")

            for index, answer in enumerate(possible_answers):
                self.multiple_buttons[index].get_child().set_label(answer)
                if answer == question.correct_answer:
                    self.correct_button = self.multiple_buttons[index]

        else:
            self.answers_stack.set_visible_child_name("true_false_answers")

            for index, answer in enumerate(possible_answers):
                self.true_false_buttons[index].set_label(_(answer))
                if answer == question.correct_answer:
                    self.correct_button = self.true_false_buttons[index]

    def first_question(self):
        self.stack.set_visible_child_name("question_page")
        self.start_button_stack.set_visible_child_name("label")
        self.home_button.set_sensitive(True)

        if self.empty_token:
            self.stack.set_visible_child_name("empty_token_page")
            self.home_button.set_sensitive(True)
        elif self.no_connection:
            self.stack.set_visible_child_name("connection_error_page")
            self.home_button.set_sensitive(True)
        else:
            self.show_question()

    def load_next_question(self):
        self.has_responded = False
        self.open_trivia_db.questions.pop(0)
        if self.empty_token:
            self.stack.set_visible_child_name("empty_token_page")
            self.home_button.set_sensitive(True)
        elif self.no_connection:
            self.stack.set_visible_child_name("connection_error_page")
            self.home_button.set_sensitive(True)
        else:
            if len(self.open_trivia_db.questions) == 0:
                # self.open_trivia_db.get_new_trivia_questions(self.amount, self.selected_category, self.selected_difficulty, self.selected_type)
                pass
            elif len(self.open_trivia_db.questions) < 2:
                th = threading.Thread(target=self.open_trivia_db.get_new_trivia_questions, args=(self.amount, self.selected_category, self.selected_difficulty, self.selected_type))
                th.start()

            self.show_question()

    def on_got_questions(self, *args):
        self.start_button_stack.set_visible_child_name("label")
        self.retry_button_stack.set_visible_child_name("label")
        if self.stack.get_visible_child_name() != "question_page":
            self.first_question()

    @Gtk.Template.Callback("on_start_button_clicked")
    def on_start_button_clicked(self, btn):
        self.selected_difficulty = self.difficulties[self.difficulty_row.get_selected()]
        self.selected_category = self.categories[self.category_row.get_selected()]
        self.selected_type = self.types[self.type_row.get_selected()]

        self.start_button_stack.set_visible_child_name("spinner")

        th = threading.Thread(
            target=self.open_trivia_db.get_new_trivia_questions,
            args=(self.amount, self.selected_category, self.selected_difficulty, self.selected_type))
        th.start()

    @Gtk.Template.Callback("on_answer_button_clicked")
    def on_answer_button_clicked(self, btn):
        if self.has_responded:
            return
        self.has_responded = True

        try:
            question = self.open_trivia_db.questions[0]
        except Exception:
            return

        if btn == self.correct_button:
            btn.add_css_class("success")
            GLib.timeout_add(1000, self.load_next_question)
        else:
            btn.add_css_class("error")
            self.correct_button.add_css_class("success")
            GLib.timeout_add(1000, self.load_next_question)

    @Gtk.Template.Callback("on_retry_button_clicked")
    def on_retry_button_clicked(self, btn):
        self.retry_button_stack.set_visible_child_name("spinner")

        self.empty_token = False
        self.no_connection = False

        th = threading.Thread(
            target=self.open_trivia_db.get_new_trivia_questions,
            args=(self.amount, self.selected_category, self.selected_difficulty, self.selected_type))
        th.start()

    @Gtk.Template.Callback("on_reset_button_clicked")
    def on_reset_button_clicked(self, btn):
        self.reset_button_stack.set_visible_child_name("spinner")

        th = threading.Thread(
            target=self.open_trivia_db.reset_open_trivia_token)
        th.start()

    @Gtk.Template.Callback("on_home_button_clicked")
    def on_home_button_clicked(self, btn):
        self.open_trivia_db.reset_questions()
        self.stack.set_visible_child_name("home_page")
        self.home_button.set_sensitive(False)

        self.empty_token = False
        self.no_connection = False

        self.has_responded = False
