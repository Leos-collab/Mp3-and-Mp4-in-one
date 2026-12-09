"""Aplicação unificada NEXUS // Media Suite: Baixar MP3, Baixar MP4 e Converter MP4 para MP3."""

import os
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Callable, Dict

import customtkinter as ctk

from media_core import (
    SUPPORTED_VIDEO_EXTENSIONS,
    convert_video_to_mp3,
    download_media,
    format_bytes,
    merge_leftover_streams,
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

PALETTE = {
    "bg_dark": "#0a0c14",
    "card_bg": "#121626",
    "card_border": "#1e2640",
    "card_inner": "#0d101d",
    "cyan": "#00f0ff",
    "cyan_hover": "#00bcd4",
    "cyan_dim": "#005a66",
    "blue": "#2563eb",
    "blue_hover": "#1d4ed8",
    "purple": "#7928ca",
    "purple_hover": "#9333ea",
    "green": "#10b981",
    "text_bright": "#f8fafc",
    "text_muted": "#94a3b8",
    "text_accent": "#818cf8",
    "text_dim": "#64748b",
    "danger": "#ef4444",
}

MP3_BITRATES_MAP = {
    "128 kbps": "128k",
    "192 kbps (Padrão)": "192k",
    "256 kbps": "256k",
    "320 kbps [HQ]": "320k",
}

MP4_QUALITIES_MAP = {
    "Melhor Qualidade (Full HD / 4K)": "best",
    "1080p (Full HD)": "1080p",
    "720p (HD)": "720p",
    "480p (SD)": "480p",
}


def open_folder_in_explorer(folder: str) -> None:
    """Abre uma pasta no explorador de arquivos do sistema."""
    if not folder or not os.path.exists(folder):
        messagebox.showwarning("Aviso", "A pasta selecionada não existe.")
        return
    if sys.platform == "win32":
        os.startfile(folder)
    else:
        subprocess.run(["xdg-open", str(folder)])


class DownloadTabFrame(ctk.CTkFrame):
    """Aba reutilizável para download de MP3 ou MP4 via yt-dlp + FFmpeg."""

    def __init__(
        self,
        master,
        mode: str,
        title: str,
        subtitle: str,
        option_label: str,
        options_map: Dict[str, str],
        default_option: str,
        default_dir: str,
        button_text: str,
        accent_color: str,
        accent_hover: str,
        on_status_badge: Callable[[str, str, str], None],
    ):
        super().__init__(master, fg_color="transparent")
        self.mode = mode
        self.options_map = options_map
        self.default_dir = default_dir
        self.button_text = button_text
        self.accent_color = accent_color
        self.accent_hover = accent_hover
        self.on_status_badge = on_status_badge

        os.makedirs(self.default_dir, exist_ok=True)
        self.dest_folder = ctk.StringVar(value=self.default_dir)
        self.selected_option = ctk.StringVar(value=default_option)
        self.is_downloading = False

        self._build_ui(title, subtitle, option_label)

    def _build_ui(self, title: str, subtitle: str, option_label: str) -> None:
        # Cabeçalho da aba
        intro = ctk.CTkFrame(self, fg_color="transparent")
        intro.pack(fill="x", pady=(4, 12))

        ctk.CTkLabel(
            intro,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"),
            text_color=PALETTE["text_bright"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            intro,
            text=subtitle,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        # Card 1: URL
        url_card = self._create_card()
        url_card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            url_card,
            text="[ 01 ]  LINK DO VÍDEO / MÚSICA",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"],
        ).pack(anchor="w", padx=16, pady=(12, 8))

        url_row = ctk.CTkFrame(url_card, fg_color="transparent")
        url_row.pack(fill="x", padx=16, pady=(0, 14))

        self.url_entry = ctk.CTkEntry(
            url_row,
            placeholder_text="Cole aqui a URL do YouTube, TikTok, Instagram, Twitter/X...",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            fg_color=PALETTE["card_inner"],
            border_color=PALETTE["card_border"],
            height=38,
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            url_row,
            text="📋 Colar",
            width=84,
            height=38,
            fg_color="#1e2640",
            hover_color="#2d375a",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._paste_clipboard,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            url_row,
            text="🧹 Limpar",
            width=84,
            height=38,
            fg_color="transparent",
            hover_color="#33141e",
            text_color="#f87171",
            border_width=1,
            border_color="#7f1d1d",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._clear_url,
        ).pack(side="left")

        # Card 2: Qualidade e Pasta de Destino
        cfg_card = self._create_card()
        cfg_card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            cfg_card,
            text=f"[ 02 ]  {option_label.upper()} & DESTINO",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"],
        ).pack(anchor="w", padx=16, pady=(12, 8))

        opt_row = ctk.CTkFrame(cfg_card, fg_color="transparent")
        opt_row.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkLabel(
            opt_row,
            text=f"{option_label}:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_bright"],
            width=145,
            anchor="w",
        ).pack(side="left")

        self.option_menu = ctk.CTkOptionMenu(
            opt_row,
            values=list(self.options_map.keys()),
            variable=self.selected_option,
            fg_color="#181e33",
            button_color="#242d4a",
            button_hover_color="#323e66",
            dropdown_fg_color=PALETTE["card_bg"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
            height=34,
        )
        self.option_menu.pack(side="left", fill="x", expand=True)

        dir_row = ctk.CTkFrame(cfg_card, fg_color="transparent")
        dir_row.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkLabel(
            dir_row,
            text="Salvar na pasta:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_bright"],
            width=145,
            anchor="w",
        ).pack(side="left")

        self.folder_entry = ctk.CTkEntry(
            dir_row,
            textvariable=self.dest_folder,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color=PALETTE["card_inner"],
            border_color=PALETTE["card_border"],
            height=34,
        )
        self.folder_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            dir_row,
            text="📁 Alterar",
            width=86,
            height=34,
            fg_color="#1e2640",
            hover_color="#2d375a",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._choose_folder,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            dir_row,
            text="↗ Abrir",
            width=74,
            height=34,
            fg_color="#181f33",
            hover_color="#263152",
            text_color=PALETTE["cyan"],
            border_width=1,
            border_color=PALETTE["card_border"],
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=lambda: open_folder_in_explorer(self.dest_folder.get().strip()),
        ).pack(side="left")

        # Card 3: Progresso e Botão Principal
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", side="bottom", pady=(6, 0))

        self.progress_bar = ctk.CTkProgressBar(
            bottom,
            fg_color="#151b2e",
            progress_color=self.accent_color,
            height=10,
            corner_radius=5,
        )
        self.progress_bar.pack(fill="x", pady=(0, 6))
        self.progress_bar.set(0.0)

        status_row = ctk.CTkFrame(bottom, fg_color="transparent")
        status_row.pack(fill="x", pady=(0, 10))

        self.status_label = ctk.CTkLabel(
            status_row,
            text="Aguardando link para download...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_accent"],
        )
        self.status_label.pack(side="left")

        self.details_label = ctk.CTkLabel(
            status_row,
            text="0%",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=PALETTE["cyan"],
        )
        self.details_label.pack(side="right")

        self.action_btn = ctk.CTkButton(
            bottom,
            text=self.button_text,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color=self.accent_color,
            hover_color=self.accent_hover,
            text_color="#ffffff",
            corner_radius=10,
            height=46,
            command=self._start_download_thread,
        )
        self.action_btn.pack(fill="x")

    def _create_card(self) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            self,
            fg_color=PALETTE["card_bg"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["card_border"],
        )

    def _paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get().strip()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, text)
        except Exception:
            pass

    def _clear_url(self) -> None:
        self.url_entry.delete(0, "end")
        self.progress_bar.set(0.0)
        self.status_label.configure(text="Pronto.")
        self.details_label.configure(text="0%")

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.dest_folder.get())
        if folder:
            self.dest_folder.set(folder)

    def _update_progress(self, info: dict) -> None:
        status = info.get("status")
        if status == "downloading":
            pct = float(info.get("percent", 0.0))
            speed = format_bytes(info.get("speed", 0)) + "/s"
            eta = f"{int(info.get('eta', 0))}s" if info.get("eta") else "--"
            filename = info.get("filename", "")
            short_name = f"{filename[:42]}..." if len(filename) > 42 else filename

            self.progress_bar.set(max(0.0, min(1.0, pct / 100.0)))
            self.status_label.configure(
                text=f"Baixando: {short_name}" if short_name else "Baixando..."
            )
            self.details_label.configure(text=f"{pct:5.1f}%  |  {speed}  |  ETA: {eta}")
        elif status == "processing":
            self.progress_bar.set(1.0)
            self.status_label.configure(text="Fluxo baixado. Preparando pós-processamento...")
            self.details_label.configure(text="Aguarde...")
        elif status == "postprocessing":
            self.progress_bar.set(1.0)
            self.status_label.configure(text=info.get("step", "Processando com FFmpeg..."))
            self.details_label.configure(text="FFmpeg")
        elif status == "finished":
            self.progress_bar.set(1.0)
            self.status_label.configure(text="Finalizando arquivo...")
            self.details_label.configure(text="100%")

    def _start_download_thread(self) -> None:
        if self.is_downloading:
            return

        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Aviso", "Por favor, insira ou cole a URL antes de baixar.")
            self.url_entry.focus()
            return

        folder = self.dest_folder.get().strip() or self.default_dir
        option_value = self.options_map.get(self.selected_option.get())

        self.is_downloading = True
        self.action_btn.configure(state="disabled", fg_color="#334155", text="⏳ BAIXANDO...")
        self.progress_bar.set(0.0)
        self.status_label.configure(text="Conectando e obtendo informações...")
        self.details_label.configure(text="0%")
        self.on_status_badge("● DOWNLOADING...", "#38bdf8", "#075985")

        threading.Thread(
            target=self._download_worker,
            args=(url, folder, option_value),
            daemon=True,
        ).start()

    def _download_worker(self, url: str, folder: str, option_value: str) -> None:
        try:
            def callback(info: dict) -> None:
                self.after(0, self._update_progress, info)

            kwargs = {
                "url": url,
                "output_dir": folder,
                "mode": self.mode,
                "progress_callback": callback,
            }
            if self.mode == "mp3":
                kwargs["mp3_bitrate"] = option_value
            else:
                kwargs["quality"] = option_value

            title = download_media(**kwargs)
            self.after(0, self._on_download_success, title, folder)
        except Exception as exc:
            self.after(0, self._on_download_error, str(exc))

    def _on_download_success(self, title: str, folder: str) -> None:
        self.is_downloading = False
        self.progress_bar.set(1.0)
        self.status_label.configure(text=f"✅ Concluído: {title}")
        self.details_label.configure(text="100%")
        self.action_btn.configure(
            state="normal", fg_color=self.accent_color, text=self.button_text
        )
        self.on_status_badge("✔ COMPLETED", PALETTE["green"], "#064e3b")
        messagebox.showinfo(
            "Download Concluído",
            f"Download finalizado com sucesso!\n\nTítulo:\n{title}\n\nPasta:\n{folder}",
        )

    def _on_download_error(self, err_msg: str) -> None:
        self.is_downloading = False
        self.status_label.configure(text="❌ Ocorreu um erro durante o download.")
        self.details_label.configure(text="ERRO")
        self.action_btn.configure(
            state="normal", fg_color=self.accent_color, text=self.button_text
        )
        self.on_status_badge("▲ ERROR", "#f59e0b", "#78350f")
        messagebox.showerror(
            "Erro no Download",
            f"Não foi possível concluir o download:\n\n{err_msg}",
        )


class ConverterTabFrame(ctk.CTkFrame):
    """Aba de conversão local de arquivos de vídeo (MP4, MKV, etc.) para MP3."""

    def __init__(self, master, on_status_badge: Callable[[str, str, str], None]):
        super().__init__(master, fg_color="transparent")
        self.on_status_badge = on_status_badge

        self.files_queue = []
        self.output_dir = ctk.StringVar(value="")
        self.is_custom_dir = ctk.BooleanVar(value=False)
        self.selected_bitrate = ctk.StringVar(value="320 kbps [HQ]")
        self.is_converting = False
        self.last_destination = None

        self._build_ui()

    def _build_ui(self) -> None:
        # Card 3 (Ancorado embaixo primeiro para nunca ser cortado)
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(2, 0))

        self.progress_bar = ctk.CTkProgressBar(
            bottom,
            fg_color="#151b2e",
            progress_color=PALETTE["cyan"],
            height=10,
            corner_radius=5,
        )
        self.progress_bar.pack(fill="x", pady=(0, 6))
        self.progress_bar.set(0.0)

        status_row = ctk.CTkFrame(bottom, fg_color="transparent")
        status_row.pack(fill="x", pady=(0, 8))

        self.lbl_status = ctk.CTkLabel(
            status_row,
            text="Pronto para processar.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_accent"],
        )
        self.lbl_status.pack(side="left")

        self.lbl_percent = ctk.CTkLabel(
            status_row,
            text="0%",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=PALETTE["cyan"],
        )
        self.lbl_percent.pack(side="right")

        action_row = ctk.CTkFrame(bottom, fg_color="transparent")
        action_row.pack(fill="x")

        self.btn_convert = ctk.CTkButton(
            action_row,
            text="⚡ INICIAR CONVERSÃO // EXTRAIR MP3",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color="#0284c7",
            hover_color="#0369a1",
            text_color="#ffffff",
            corner_radius=10,
            height=44,
            command=self._start_conversion_thread,
        )
        self.btn_convert.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_open = ctk.CTkButton(
            action_row,
            text="📂 ABRIR DESTINO",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color="#181f33",
            hover_color="#263152",
            text_color=PALETTE["cyan"],
            border_width=1,
            border_color=PALETTE["card_border"],
            corner_radius=10,
            width=150,
            height=44,
            state="disabled",
            command=lambda: open_folder_in_explorer(self.last_destination),
        )
        self.btn_open.pack(side="right")

        # Card 2: Configurações de áudio e destino (ancorado acima dos botões)
        settings_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["card_bg"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["card_border"],
        )
        settings_card.pack(side="bottom", fill="x", pady=(0, 10))

        ctk.CTkLabel(
            settings_card,
            text="[ 02 ]  CONFIGURAÇÃO DE ÁUDIO & DESTINO",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"],
        ).pack(anchor="w", padx=16, pady=(10, 6))

        bitrate_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        bitrate_frame.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(
            bitrate_frame,
            text="Qualidade do Áudio:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_bright"],
        ).pack(side="left", padx=(0, 12))

        ctk.CTkSegmentedButton(
            bitrate_frame,
            values=list(MP3_BITRATES_MAP.keys()),
            variable=self.selected_bitrate,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            selected_color=PALETTE["cyan_dim"],
            selected_hover_color=PALETTE["cyan_hover"],
            unselected_color="#181e33",
            unselected_hover_color="#242d4a",
            corner_radius=8,
        ).pack(side="left", fill="x", expand=True)

        dest_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        dest_frame.pack(fill="x", padx=16, pady=(8, 12))

        self.switch_custom = ctk.CTkSwitch(
            dest_frame,
            text="Definir pasta personalizada de destino (padrão: mesma pasta do vídeo)",
            variable=self.is_custom_dir,
            command=self._toggle_destination_entry,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_dim"],
            progress_color=PALETTE["cyan"],
            button_color="#ffffff",
            button_hover_color="#cbd5e1",
        )
        self.switch_custom.pack(anchor="w", pady=(0, 6))

        dest_box = ctk.CTkFrame(dest_frame, fg_color="transparent")
        dest_box.pack(fill="x")

        self.entry_dest = ctk.CTkEntry(
            dest_box,
            textvariable=self.output_dir,
            placeholder_text="Selecione um diretório...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#0a0c16",
            border_color=PALETTE["card_border"],
            state="disabled",
            height=32,
        )
        self.entry_dest.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_browse = ctk.CTkButton(
            dest_box,
            text="Procurar...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#1e2640",
            hover_color="#2d375a",
            text_color=PALETTE["text_bright"],
            corner_radius=8,
            width=96,
            height=32,
            state="disabled",
            command=self._browse_output_dir,
        )
        self.btn_browse.pack(side="right")

        # Card 1: Fila de vídeos (preenche apenas o espaço restante)
        queue_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["card_bg"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["card_border"],
        )
        queue_card.pack(side="top", fill="both", expand=True, pady=(4, 10))

        queue_header = ctk.CTkFrame(queue_card, fg_color="transparent")
        queue_header.pack(fill="x", padx=16, pady=(10, 6))

        ctk.CTkLabel(
            queue_header,
            text="[ 01 ]  FILA DE VÍDEOS PARA CONVERSÃO",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"],
        ).pack(side="left")

        self.lbl_queue_stats = ctk.CTkLabel(
            queue_header,
            text="0 vídeos selecionados",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_dim"],
        )
        self.lbl_queue_stats.pack(side="right")

        actions_bar = ctk.CTkFrame(queue_card, fg_color="transparent")
        actions_bar.pack(fill="x", padx=16, pady=(0, 8))

        ctk.CTkButton(
            actions_bar,
            text="+ ADICIONAR VÍDEOS",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=PALETTE["cyan_dim"],
            hover_color=PALETTE["cyan_hover"],
            text_color=PALETTE["cyan"],
            border_width=1,
            border_color=PALETTE["cyan"],
            corner_radius=8,
            height=34,
            command=self._select_videos,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_bar,
            text="📁 ADICIONAR PASTA",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            fg_color="#181e33",
            hover_color="#242d4a",
            text_color=PALETTE["text_bright"],
            border_width=1,
            border_color=PALETTE["card_border"],
            corner_radius=8,
            height=34,
            command=self._select_folder_videos,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions_bar,
            text="🗑 LIMPAR FILA",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="transparent",
            hover_color="#33141e",
            text_color="#f87171",
            border_width=1,
            border_color="#7f1d1d",
            corner_radius=8,
            height=34,
            command=self._clear_queue,
        ).pack(side="left")

        self.scroll_frame = ctk.CTkScrollableFrame(
            queue_card,
            fg_color=PALETTE["card_inner"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["card_border"],
            height=120,
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self._refresh_queue_display()

    def _select_videos(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in SUPPORTED_VIDEO_EXTENSIONS)
        files = filedialog.askopenfilenames(
            title="Selecione os vídeos para extrair áudio",
            filetypes=[("Arquivos de Vídeo", patterns), ("Todos os Arquivos", "*.*")],
        )
        if not files:
            return
        for file_path in files:
            resolved = str(Path(file_path).resolve())
            if resolved not in self.files_queue:
                self.files_queue.append(resolved)
        self._refresh_queue_display()

    def _select_folder_videos(self) -> None:
        folder = filedialog.askdirectory(title="Selecione uma pasta com vídeos")
        if not folder:
            return
        added = 0
        for item in sorted(Path(folder).iterdir()):
            if item.is_file() and item.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS:
                resolved = str(item.resolve())
                if resolved not in self.files_queue:
                    self.files_queue.append(resolved)
                    added += 1
        if added == 0:
            messagebox.showinfo("Pasta Vazia", "Nenhum arquivo de vídeo compatível encontrado na pasta.")
        self._refresh_queue_display()

    def _remove_video(self, file_path: str) -> None:
        if self.is_converting:
            return
        if file_path in self.files_queue:
            self.files_queue.remove(file_path)
            self._refresh_queue_display()

    def _clear_queue(self) -> None:
        if self.is_converting:
            return
        self.files_queue.clear()
        self._refresh_queue_display()
        self.progress_bar.set(0.0)
        self.lbl_percent.configure(text="0%")
        self.lbl_status.configure(text="Fila limpa. Aguardando novos vídeos.")

    def _refresh_queue_display(self) -> None:
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        count = len(self.files_queue)
        if count == 0:
            ctk.CTkLabel(
                self.scroll_frame,
                text="◈ NENHUM VÍDEO CARREGADO ◈\nClique em '+ ADICIONAR VÍDEOS' ou '📁 ADICIONAR PASTA' para selecionar arquivos.",
                font=ctk.CTkFont(family="Consolas", size=12),
                text_color=PALETTE["text_dim"],
                justify="center",
            ).pack(pady=42)
            self.lbl_queue_stats.configure(text="0 vídeos selecionados")
            return

        total_bytes = 0
        for f_path in self.files_queue:
            path_obj = Path(f_path)
            size_str = "0 B"
            if path_obj.exists():
                sz = path_obj.stat().st_size
                total_bytes += sz
                size_str = format_bytes(sz)

            row = ctk.CTkFrame(
                self.scroll_frame,
                fg_color="#161b2e",
                corner_radius=8,
                border_width=1,
                border_color="#222b48",
            )
            row.pack(fill="x", padx=4, pady=3)

            ctk.CTkLabel(
                row,
                text=f"🎬  {path_obj.name}",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color=PALETTE["text_bright"],
                anchor="w",
            ).pack(side="left", padx=12, pady=8, fill="x", expand=True)

            ctk.CTkLabel(
                row,
                text=size_str,
                font=ctk.CTkFont(family="Consolas", size=11),
                text_color=PALETTE["cyan"],
                width=80,
            ).pack(side="left", padx=6)

            ctk.CTkButton(
                row,
                text="✕",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                fg_color="transparent",
                hover_color="#3b111a",
                text_color=PALETTE["danger"],
                width=30,
                height=26,
                corner_radius=6,
                command=lambda fp=f_path: self._remove_video(fp),
            ).pack(side="right", padx=8)

        total_size_str = format_bytes(total_bytes)
        self.lbl_queue_stats.configure(
            text=f"{count} vídeo{'s' if count > 1 else ''}  •  Total: {total_size_str}"
        )
        self.lbl_status.configure(text=f"Pronto para converter {count} vídeo(s).")

    def _toggle_destination_entry(self) -> None:
        if self.is_custom_dir.get():
            self.entry_dest.configure(state="normal")
            self.btn_browse.configure(state="normal")
            self.switch_custom.configure(text_color=PALETTE["cyan"])
        else:
            self.entry_dest.configure(state="disabled")
            self.btn_browse.configure(state="disabled")
            self.switch_custom.configure(text_color=PALETTE["text_dim"])

    def _browse_output_dir(self) -> None:
        folder = filedialog.askdirectory(title="Selecione o diretório de destino dos MP3s")
        if folder:
            self.output_dir.set(folder)

    def _start_conversion_thread(self) -> None:
        if self.is_converting:
            return

        if not self.files_queue:
            messagebox.showwarning("Fila Vazia", "Adicione ao menos um vídeo antes de converter.")
            return

        dest_dir = None
        if self.is_custom_dir.get():
            dest_dir = self.output_dir.get().strip()
            if not dest_dir:
                messagebox.showwarning("Destino Inválido", "Informe uma pasta de destino válida.")
                return

        bitrate = MP3_BITRATES_MAP.get(self.selected_bitrate.get(), "320k")

        self.is_converting = True
        self.btn_convert.configure(state="disabled", fg_color="#334155")
        self.btn_open.configure(state="disabled")
        self.progress_bar.set(0.0)
        self.lbl_percent.configure(text="0%")
        self.on_status_badge("● CONVERTING...", "#38bdf8", "#075985")

        threading.Thread(
            target=self._run_conversion,
            args=(list(self.files_queue), dest_dir, bitrate),
            daemon=True,
        ).start()

    def _run_conversion(self, files, dest_dir, bitrate) -> None:
        total = len(files)
        successes = 0
        errors = []
        last_dir = None

        for idx, file_path in enumerate(files, start=1):
            name = Path(file_path).name
            self.after(0, lambda i=idx, t=total, n=name: self.lbl_status.configure(
                text=f"Processando [{i}/{t}]: {n}"
            ))
            try:
                out = convert_video_to_mp3(file_path, output_dir=dest_dir, bitrate=bitrate)
                last_dir = str(Path(out).parent)
                successes += 1
            except Exception as exc:
                errors.append(f"{name}: {exc}")

            pct = idx / total
            self.after(0, lambda p=pct: (
                self.progress_bar.set(p),
                self.lbl_percent.configure(text=f"{int(p * 100)}%"),
            ))

        self.after(0, self._conversion_finished, successes, total, errors, last_dir)

    def _conversion_finished(self, successes, total, errors, last_dir) -> None:
        self.is_converting = False
        self.last_destination = last_dir
        self.btn_convert.configure(state="normal", fg_color="#0284c7")

        if last_dir and Path(last_dir).exists():
            self.btn_open.configure(state="normal")

        if errors:
            self.on_status_badge("▲ WARNINGS", "#f59e0b", "#78350f")
            self.lbl_status.configure(text=f"Finalizado: {successes} de {total} convertidos com sucesso.")
            msg = f"{successes} de {total} arquivos convertidos.\n\nErros:\n" + "\n".join(errors[:4])
            messagebox.showwarning("Aviso de Conversão", msg)
        else:
            self.on_status_badge("✔ CONVERSION DONE", PALETTE["green"], "#064e3b")
            self.lbl_status.configure(text=f"Sucesso total! {successes} arquivo(s) MP3 gerado(s).")
            messagebox.showinfo(
                "Sucesso",
                f"Todos os {successes} vídeo(s) foram convertidos para MP3 com sucesso!",
            )


class MediaSuiteApp(ctk.CTk):
    """Janela principal integrando Baixador MP3, Baixador MP4 e Conversor MP4 -> MP3."""

    def __init__(self):
        super().__init__()
        self.title("⚡ NEXUS // MEDIA SUITE — MP3, MP4 & Conversor")
        self.geometry("840x760")
        self.minsize(740, 660)
        self.configure(fg_color=PALETTE["bg_dark"])

        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.mp3_default_dir = os.path.join(base_dir, "Downloads", "MP3")
        self.mp4_default_dir = os.path.join(base_dir, "Downloads", "MP4")

        threading.Thread(
            target=merge_leftover_streams,
            args=(self.mp4_default_dir,),
            daemon=True,
        ).start()

        self._build_ui()

    def _build_ui(self) -> None:
        main_box = ctk.CTkFrame(self, fg_color="transparent")
        main_box.pack(fill="both", expand=True, padx=22, pady=18)

        # Cabeçalho Global
        header_frame = ctk.CTkFrame(main_box, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 12))

        top_bar = ctk.CTkFrame(header_frame, fg_color="transparent")
        top_bar.pack(fill="x")

        ctk.CTkLabel(
            top_bar,
            text="◈ NEXUS // MEDIA SUITE",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["cyan"],
        ).pack(side="left")

        self.badge_status = ctk.CTkLabel(
            top_bar,
            text="● SYSTEM READY",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=PALETTE["green"],
            fg_color="#064e3b",
            corner_radius=8,
            padx=10,
            pady=3,
        )
        self.badge_status.pack(side="right")

        ctk.CTkLabel(
            header_frame,
            text="CENTRAL UNIFICADA:  BAIXAR MP3  •  BAIXAR MP4  •  CONVERTER MP4 ➔ MP3",
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=PALETTE["text_dim"],
        ).pack(anchor="w", pady=(3, 0))

        # Abas Unificadas
        self.tabview = ctk.CTkTabview(
            main_box,
            fg_color=PALETTE["bg_dark"],
            segmented_button_fg_color=PALETTE["card_bg"],
            segmented_button_selected_color=PALETTE["cyan_dim"],
            segmented_button_selected_hover_color=PALETTE["cyan_hover"],
            segmented_button_unselected_color=PALETTE["card_bg"],
            segmented_button_unselected_hover_color="#1a2038",
            text_color=PALETTE["text_bright"],
            border_width=1,
            border_color=PALETTE["card_border"],
            corner_radius=12,
        )
        self.tabview.pack(fill="both", expand=True)

        tab_mp3 = self.tabview.add("  🎵 Baixar MP3  ")
        tab_mp4 = self.tabview.add("  🎬 Baixar MP4  ")
        tab_conv = self.tabview.add("  🔄 MP4 para MP3  ")

        DownloadTabFrame(
            tab_mp3,
            mode="mp3",
            title="🎵 Baixador de Áudio (MP3)",
            subtitle="Baixe músicas e áudios diretamente de links do YouTube, TikTok, Instagram e mais.",
            option_label="Qualidade MP3",
            options_map=MP3_BITRATES_MAP,
            default_option="192 kbps (Padrão)",
            default_dir=self.mp3_default_dir,
            button_text="⬇ BAIXAR MP3",
            accent_color=PALETTE["purple"],
            accent_hover=PALETTE["purple_hover"],
            on_status_badge=self._set_status_badge,
        ).pack(fill="both", expand=True, padx=10, pady=8)

        DownloadTabFrame(
            tab_mp4,
            mode="mp4",
            title="🎬 Baixador de Vídeos (MP4)",
            subtitle="Baixe vídeos em alta definição do YouTube, TikTok, Instagram Reels e Twitter/X com áudio AAC.",
            option_label="Qualidade Vídeo",
            options_map=MP4_QUALITIES_MAP,
            default_option="Melhor Qualidade (Full HD / 4K)",
            default_dir=self.mp4_default_dir,
            button_text="⬇ BAIXAR MP4",
            accent_color=PALETTE["blue"],
            accent_hover=PALETTE["blue_hover"],
            on_status_badge=self._set_status_badge,
        ).pack(fill="both", expand=True, padx=10, pady=8)

        ConverterTabFrame(
            tab_conv,
            on_status_badge=self._set_status_badge,
        ).pack(fill="both", expand=True, padx=10, pady=8)

    def _set_status_badge(self, text: str, text_color: str, fg_color: str) -> None:
        self.badge_status.configure(text=text, text_color=text_color, fg_color=fg_color)


def main() -> None:
    app = MediaSuiteApp()
    app.mainloop()


if __name__ == "__main__":
    main()
