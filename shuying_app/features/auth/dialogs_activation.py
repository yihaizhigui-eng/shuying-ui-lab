# -*- coding: utf-8 -*-
"""Activation code dialog flow."""

from __future__ import annotations

import math
import random
import re
import threading
import time
import tkinter as tk
from datetime import date
from tkinter import messagebox

from shuying_app.ui.components.widgets import OcrPillButton, StyledDropdown

_deps = {}
AUTH_SERVER_URL = ""
LICENSE_CARD_LABELS = ()
REGISTER_ACTIVATION_CODE_PLACEHOLDER = ""
REGISTER_EMAIL_CODE_COOLDOWN_SECONDS = 60
AuthServerError = Exception


def configure_auth_activation_dialog_dependencies(**deps):
    global AUTH_SERVER_URL, LICENSE_CARD_LABELS, REGISTER_ACTIVATION_CODE_PLACEHOLDER, REGISTER_EMAIL_CODE_COOLDOWN_SECONDS, AuthServerError
    _deps.update(deps)
    AUTH_SERVER_URL = deps.get("AUTH_SERVER_URL", AUTH_SERVER_URL)
    LICENSE_CARD_LABELS = deps.get("LICENSE_CARD_LABELS", LICENSE_CARD_LABELS)
    REGISTER_ACTIVATION_CODE_PLACEHOLDER = deps.get("REGISTER_ACTIVATION_CODE_PLACEHOLDER", REGISTER_ACTIVATION_CODE_PLACEHOLDER)
    REGISTER_EMAIL_CODE_COOLDOWN_SECONDS = deps.get("REGISTER_EMAIL_CODE_COOLDOWN_SECONDS", REGISTER_EMAIL_CODE_COOLDOWN_SECONDS)
    AuthServerError = deps.get("AuthServerError", AuthServerError)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"auth dialog dependency not configured: {name}")
    return value


def build_license_display(*args, **kwargs):
    return _dep("build_license_display")(*args, **kwargs)

def call_auth_server(*args, **kwargs):
    return _dep("call_auth_server")(*args, **kwargs)

def clear_login_credential_cache(*args, **kwargs):
    return _dep("clear_login_credential_cache")(*args, **kwargs)

def format_auth_server_error_message(*args, **kwargs):
    return _dep("format_auth_server_error_message")(*args, **kwargs)

def get_license_card_label(*args, **kwargs):
    return _dep("get_license_card_label")(*args, **kwargs)

def get_license_card_type_from_label(*args, **kwargs):
    return _dep("get_license_card_type_from_label")(*args, **kwargs)

def is_membership_valid_status(*args, **kwargs):
    return _dep("is_membership_valid_status")(*args, **kwargs)

def load_license_status(*args, **kwargs):
    return _dep("load_license_status")(*args, **kwargs)

def load_login_credential_cache(*args, **kwargs):
    return _dep("load_login_credential_cache")(*args, **kwargs)

def merge_auth_subscription_status(*args, **kwargs):
    return _dep("merge_auth_subscription_status")(*args, **kwargs)

def normalize_license_status(*args, **kwargs):
    return _dep("normalize_license_status")(*args, **kwargs)

def parse_license_expiry(*args, **kwargs):
    return _dep("parse_license_expiry")(*args, **kwargs)

def rounded_rect(*args, **kwargs):
    return _dep("rounded_rect")(*args, **kwargs)

def save_license_status(*args, **kwargs):
    return _dep("save_license_status")(*args, **kwargs)

def save_login_credential_cache(*args, **kwargs):
    return _dep("save_login_credential_cache")(*args, **kwargs)


class AuthActivationDialogMixin:
    def open_activation_code_dialog(self):
        self.license_status = normalize_license_status(load_license_status())
        if not self.license_status.get("logged_in") or not self.license_status.get("access_token"):
            messagebox.showinfo("兑换激活码", "请先登录账号后再兑换激活码。")
            self.open_login_dialog()
            return
        if getattr(self, "activation_dialog", None) and self.activation_dialog.winfo_exists():
            self.activation_dialog.lift()
            self.activation_dialog.focus_force()
            return

        dialog = tk.Toplevel(self)
        dialog.title("充值述影账户")
        dialog.configure(bg="#ffffff")
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        self.center_dialog(dialog, 500, 360)
        self.activation_dialog = dialog

        def close_dialog():
            if getattr(self, "activation_submit_in_progress", False):
                return
            self._stop_activation_loading_animation()
            self.activation_dialog = None
            dialog.destroy()

        self.install_window_manager_app_close(dialog, close_dialog)

        head = tk.Frame(dialog, bg="#ffffff")
        head.pack(fill=tk.X, padx=18, pady=(18, 12))
        head.columnconfigure(0, weight=1)
        tk.Label(head, text="充值述影账户", bg="#ffffff", fg="#30343b", font=("Microsoft YaHei UI", 11, "bold")).grid(row=0, column=0, sticky="w")
        close_button = tk.Button(
            head,
            text="×",
            command=close_dialog,
            bd=0,
            bg="#ffffff",
            fg="#444",
            activebackground="#ffffff",
            activeforeground="#111",
            cursor="hand2",
            font=("Microsoft YaHei UI", 16),
        )
        close_button.grid(row=0, column=1, sticky="e")
        dialog._activation_close_button = close_button
        tk.Frame(dialog, bg="#edf0f4", height=1).pack(fill=tk.X)

        body = tk.Frame(dialog, bg="#ffffff")
        body.pack(fill=tk.BOTH, expand=True, padx=22, pady=(20, 22))
        code_var = tk.StringVar()
        placeholder = "请输入周卡/月卡/年卡/永久卡激活码"
        dialog._activation_body = body
        dialog._activation_code_var = code_var
        dialog._activation_placeholder = placeholder
        self._show_activation_form_view(dialog, body, code_var, placeholder)

    def _set_activation_dialog_closable(self, dialog=None, closable=True):
        if not dialog or not dialog.winfo_exists():
            return
        close_button = getattr(dialog, "_activation_close_button", None)
        if close_button and close_button.winfo_exists():
            close_button.configure(
                state=tk.NORMAL if closable else tk.DISABLED,
                cursor="hand2" if closable else "watch",
            )

    def _clear_activation_dialog_body(self, body=None):
        if not body or not body.winfo_exists():
            return
        for child in body.winfo_children():
            child.destroy()

    def _show_activation_form_view(self, dialog, body, code_var, placeholder, error_message=""):
        self._stop_activation_loading_animation()
        self._set_activation_dialog_closable(dialog, True)
        if not body or not body.winfo_exists():
            return
        self._clear_activation_dialog_body(body)
        body.columnconfigure(0, weight=1)
        tk.Label(
            body,
            text="请填写当前账号要使用的激活码。充值成功后，额度会绑定到该账号。",
            bg="#ffffff",
            fg="#59616d",
            font=("Microsoft YaHei UI", 9),
            anchor="w",
            justify=tk.LEFT,
            wraplength=444,
        ).grid(row=0, column=0, sticky="ew", pady=(0, 14))
        entry = self._auth_entry(body, code_var, placeholder)
        entry.grid(row=1, column=0, sticky="ew", ipady=9)
        status_label = tk.Label(
            body,
            text=error_message or "激活码只会用于本次账户充值，请核对账号后再提交。",
            bg="#ffffff",
            fg="#ef4444" if error_message else "#8a9099",
            font=("Microsoft YaHei UI", 9),
            anchor="w",
            justify=tk.LEFT,
            wraplength=444,
        )
        status_label.grid(row=2, column=0, sticky="ew", pady=(10, 16))
        tk.Button(
            body,
            text="确认充值",
            command=lambda: self.submit_activation_code_dialog(
                code_var.get(),
                dialog,
                placeholder,
                status_label,
                body,
            ),
            bd=0,
            bg="#1e9bff",
            fg="#ffffff",
            activebackground="#1488e6",
            activeforeground="#ffffff",
            cursor="hand2",
            font=("Microsoft YaHei UI", 10, "bold"),
            pady=9,
        ).grid(row=3, column=0, sticky="ew")
        try:
            entry.focus_set()
        except tk.TclError:
            pass

    def _show_activation_loading_view(self, dialog, body, account=""):
        self._set_activation_dialog_closable(dialog, False)
        if not body or not body.winfo_exists():
            return
        self._clear_activation_dialog_body(body)
        body.columnconfigure(0, weight=1)
        account_text = str(account or "").strip() or "当前登录账号"

        mark = tk.Canvas(body, width=76, height=76, bg="#ffffff", highlightthickness=0, bd=0)
        mark.grid(row=0, column=0, pady=(2, 14))
        self.activation_loading_canvas = mark

        tk.Label(
            body,
            text="正在提交充值",
            bg="#ffffff",
            fg="#30343b",
            font=("Microsoft YaHei UI", 16, "bold"),
        ).grid(row=1, column=0, sticky="ew")
        tk.Label(
            body,
            text=f"系统正在校验 {account_text} 的激活码，并同步刷新账户额度。",
            bg="#ffffff",
            fg="#6b7280",
            font=("Microsoft YaHei UI", 10),
            justify=tk.CENTER,
            wraplength=424,
        ).grid(row=2, column=0, sticky="ew", pady=(10, 12))

        progress = tk.Canvas(body, height=7, bg="#ffffff", highlightthickness=0, bd=0)
        progress.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 16))
        self.activation_loading_progress = progress

        self.activation_loading_label = tk.Label(
            body,
            text="完成前请不要关闭窗口，到账结果会自动提示。",
            bg="#ffffff",
            fg="#8a9099",
            font=("Microsoft YaHei UI", 9),
        )
        self.activation_loading_label.grid(row=4, column=0, sticky="ew", pady=(0, 18))

        tk.Button(
            body,
            text="充值处理中",
            state=tk.DISABLED,
            bd=0,
            bg="#94a3b8",
            fg="#ffffff",
            disabledforeground="#ffffff",
            cursor="watch",
            font=("Microsoft YaHei UI", 10, "bold"),
            pady=9,
        ).grid(row=5, column=0, sticky="ew")
        self.activation_loading_step = 0
        self._animate_activation_loading_view()

    def _animate_activation_loading_view(self):
        canvas = getattr(self, "activation_loading_canvas", None)
        progress = getattr(self, "activation_loading_progress", None)
        if not getattr(self, "activation_submit_in_progress", False):
            self.activation_loading_job = None
            return
        if not canvas or not canvas.winfo_exists():
            self.activation_loading_job = None
            return

        canvas.delete("all")
        rounded_rect(canvas, 7, 7, 69, 69, 14, "#f2f6fb", "#dbe5ef")
        start = (self.activation_loading_step * 18) % 360
        canvas.create_arc(24, 24, 52, 52, start=start, extent=286, style=tk.ARC, outline="#1e9bff", width=4)

        if progress and progress.winfo_exists():
            progress.delete("all")
            width = max(progress.winfo_width(), 1)
            height = max(progress.winfo_height(), 7)
            rounded_rect(progress, 0, 1, width, height - 1, 3, "#e5e7eb", None)
            bar_w = max(72, width * 0.28)
            x = ((self.activation_loading_step * 16) % int(width + bar_w)) - bar_w
            rounded_rect(progress, x, 1, x + bar_w, height - 1, 3, "#1e9bff", None)

        if self.activation_loading_label and self.activation_loading_label.winfo_exists():
            dots = "." * ((self.activation_loading_step // 5) % 4)
            self.activation_loading_label.configure(text=f"完成前请不要关闭窗口，到账结果会自动提示{dots}")

        self.activation_loading_step += 1
        try:
            self.activation_loading_job = self.after(80, self._animate_activation_loading_view)
        except tk.TclError:
            self.activation_loading_job = None

    def _stop_activation_loading_animation(self):
        if getattr(self, "activation_loading_job", None):
            try:
                self.after_cancel(self.activation_loading_job)
            except tk.TclError:
                pass
            self.activation_loading_job = None
        self.activation_loading_canvas = None
        self.activation_loading_progress = None
        self.activation_loading_label = None

    def submit_activation_code_dialog(self, activation_code, dialog=None, placeholder="", status_label=None, body=None):
        def set_status(text, color="#8a9099"):
            if status_label and status_label.winfo_exists():
                status_label.configure(text=text, fg=color)

        if getattr(self, "activation_submit_in_progress", False):
            return
        activation_code = activation_code.strip()
        if not activation_code or activation_code == placeholder:
            set_status("请填写激活码。", "#fca5a5")
            if not status_label:
                messagebox.showinfo("兑换激活码", "请填写激活码。")
            return
        if len(activation_code) < 8:
            set_status("激活码至少需要 8 位，请检查是否复制完整。", "#fca5a5")
            if not status_label:
                messagebox.showinfo("兑换激活码", "激活码至少需要 8 位，请检查是否复制完整。")
            return
        status = normalize_license_status(load_license_status())
        token = status.get("access_token")
        if not token:
            set_status("请先登录账号后再兑换激活码。", "#fca5a5")
            if not status_label:
                messagebox.showinfo("兑换激活码", "请先登录账号后再兑换激活码。")
            return

        self.activation_submit_in_progress = True
        set_status("正在提交充值，请稍候...", "#1e9bff")
        body = body or getattr(dialog, "_activation_body", None)
        self._show_activation_loading_view(dialog, body, status.get("account"))
        threading.Thread(
            target=self._activation_code_dialog_worker,
            args=(activation_code, status, token, dialog, body, placeholder),
            daemon=True,
        ).start()

    def _activation_code_dialog_worker(self, activation_code, status, token, dialog=None, body=None, placeholder=""):
        updated_status = {}
        error_message = ""
        try:
            status = dict(normalize_license_status(status))
            redeemed = call_auth_server("POST", "/activation/redeem", {"code": activation_code}, token=token)
            subscription = redeemed.get("subscription") if isinstance(redeemed, dict) else {}
            updated_status = merge_auth_subscription_status(status, account=status.get("account"), token=token, subscription=subscription)
            updated_status = self.fetch_subscription_status_from_server(updated_status)
            updated_status = save_license_status(updated_status)
        except (AuthServerError, OSError) as error:
            error_message = format_auth_server_error_message(error)
        except Exception as error:
            error_message = format_auth_server_error_message(error)
        try:
            self.after(
                0,
                lambda: self.finish_activation_code_dialog(
                    activation_code,
                    updated_status,
                    error_message,
                    dialog,
                    body,
                    placeholder,
                ),
            )
        except tk.TclError:
            pass

    def finish_activation_code_dialog(self, activation_code, updated_status, error_message, dialog=None, body=None, placeholder=""):
        self.activation_submit_in_progress = False
        self._stop_activation_loading_animation()
        if not dialog or not dialog.winfo_exists():
            self.activation_dialog = None
            return

        if error_message:
            code_var = getattr(dialog, "_activation_code_var", None) or tk.StringVar(value=activation_code)
            code_var.set(activation_code)
            self._show_activation_form_view(dialog, body or getattr(dialog, "_activation_body", None), code_var, placeholder, f"充值失败：{error_message}")
            return

        self.license_status = normalize_license_status(updated_status)
        self.refresh_license_status()
        dialog.destroy()
        self.activation_dialog = None
        if getattr(self, "member_center_dialog", None) and self.member_center_dialog.winfo_exists():
            self.member_center_dialog.destroy()
            self.member_center_dialog = None
            self.open_member_center()
        if is_membership_valid_status(self.license_status):
            self.show_target_page()
        messagebox.showinfo("充值成功", "充值成功，会员已生效。")
