import os
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
import subprocess

import customtkinter as ctk
from converter import convert_video_to_mp3

# Configuração global de aparência futurística
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Paleta de Cores Cyber / Sci-Fi
PALETTE = {
    "bg_dark": "#0a0c14",        # Fundo principal escuro profundo
    "card_bg": "#121626",        # Fundo dos cards
    "card_border": "#1e2640",    # Borda sutil dos cards
    "card_inner": "#0d101d",     # Fundo interno da lista
    "cyan": "#00f0ff",           # Ciano neon primário
    "cyan_hover": "#00bcd4",     # Ciano hover
    "cyan_dim": "#005a66",       # Ciano apagado
    "purple": "#7928ca",         # Roxo neon secundário
    "purple_hover": "#9333ea",   # Roxo hover
    "green": "#10b981",          # Verde status ativo
    "text_bright": "#f8fafc",    # Texto brilhante
    "text_muted": "#818cf8",     # Roxo claro suave
    "text_dim": "#64748b",       # Cinza escuro
    "danger": "#ef4444",         # Vermelho para remover
    "danger_hover": "#dc2626"
}

BITRATES_MAP = {
    "128 kbps": "128k",
    "192 kbps (Padrão)": "192k",
    "256 kbps": "256k",
    "320 kbps [HQ]": "320k"
}


def format_bytes(size: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


class FuturisticApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Configurações da Janela
        self.title("⚡ NEXUS // CYBER AUDIO EXTRACTOR")
        self.geometry("740x740")
        self.minsize(700, 680)
        self.configure(fg_color=PALETTE["bg_dark"])

        # Estado da Aplicação
        self.files_queue = []  # Lista de paths absolutos
        self.output_dir = ctk.StringVar(value="")
        self.is_custom_dir = ctk.BooleanVar(value=False)
        self.selected_bitrate = ctk.StringVar(value="320 kbps [HQ]")
        self.is_converting = False
        self.last_destination = None

        self._build_ui()

    def _build_ui(self):
        # Container Principal com padding
        main_box = ctk.CTkFrame(self, fg_color="transparent")
        main_box.pack(fill="both", expand=True, padx=22, pady=18)

        # ---------------- 1. CABEÇALHO FUTURÍSTICO ----------------
        header_frame = ctk.CTkFrame(main_box, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 14))

        top_bar = ctk.CTkFrame(header_frame, fg_color="transparent")
        top_bar.pack(fill="x")

        # Título com estilo Sci-Fi
        title_label = ctk.CTkLabel(
            top_bar,
            text="◈ NEXUS // AUDIO EXTRACTOR",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["cyan"]
        )
        title_label.pack(side="left")

        # Badge de Status
        self.badge_status = ctk.CTkLabel(
            top_bar,
            text="● SYSTEM READY",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=PALETTE["green"],
            fg_color="#064e3b",
            corner_radius=8,
            padx=10,
            pady=3
        )
        self.badge_status.pack(side="right")

        sub_label = ctk.CTkLabel(
            header_frame,
            text="CORE ENGINE: FFMPEG 9.0  |  HIGH-FIDELITY MP4 ➔ MP3 CONVERSION",
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=PALETTE["text_dim"]
        )
        sub_label.pack(anchor="w", pady=(3, 0))

        # ---------------- 2. CARD DE VÍDEOS / FILA ----------------
        queue_card = ctk.CTkFrame(
            main_box,
            fg_color=PALETTE["card_bg"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["card_border"]
        )
        queue_card.pack(fill="both", expand=True, pady=(0, 12))

        # Barra de ferramentas da fila
        queue_header = ctk.CTkFrame(queue_card, fg_color="transparent")
        queue_header.pack(fill="x", padx=16, pady=(14, 8))

        lbl_section1 = ctk.CTkLabel(
            queue_header,
            text="[ 01 ]  FILA DE VÍDEOS",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"]
        )
        lbl_section1.pack(side="left")

        self.lbl_queue_stats = ctk.CTkLabel(
            queue_header,
            text="0 vídeos selecionados",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_dim"]
        )
        self.lbl_queue_stats.pack(side="right")

        # Botões de Adicionar e Limpar
        actions_bar = ctk.CTkFrame(queue_card, fg_color="transparent")
        actions_bar.pack(fill="x", padx=16, pady=(0, 8))

        btn_add = ctk.CTkButton(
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
            command=self._select_videos
        )
        btn_add.pack(side="left", padx=(0, 8))

        btn_clear = ctk.CTkButton(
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
            command=self._clear_queue
        )
        btn_clear.pack(side="left")

        # Container scrollável para os vídeos
        self.scroll_frame = ctk.CTkScrollableFrame(
            queue_card,
            fg_color=PALETTE["card_inner"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["card_border"]
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        # Mensagem quando a fila está vazia
        self.empty_label = ctk.CTkLabel(
            self.scroll_frame,
            text="◈ NENHUM VÍDEO CARREGADO ◈\nClique em '+ ADICIONAR VÍDEOS' para selecionar seus arquivos.",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color=PALETTE["text_dim"],
            justify="center"
        )
        self.empty_label.pack(pady=40)

        # ---------------- 3. CARD DE CONFIGURAÇÕES DE ÁUDIO ----------------
        settings_card = ctk.CTkFrame(
            main_box,
            fg_color=PALETTE["card_bg"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["card_border"]
        )
        settings_card.pack(fill="x", pady=(0, 12))

        s_header = ctk.CTkFrame(settings_card, fg_color="transparent")
        s_header.pack(fill="x", padx=16, pady=(12, 6))

        lbl_section2 = ctk.CTkLabel(
            s_header,
            text="[ 02 ]  CONFIGURAÇÃO DE ÁUDIO & DESTINO",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=PALETTE["text_bright"]
        )
        lbl_section2.pack(side="left")

        # Seletor de Bitrate (Segmented Button estilizado)
        bitrate_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        bitrate_frame.pack(fill="x", padx=16, pady=4)

        lbl_bitrate = ctk.CTkLabel(
            bitrate_frame,
            text="Qualidade do Áudio:",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_bright"]
        )
        lbl_bitrate.pack(side="left", padx=(0, 12))

        self.seg_bitrate = ctk.CTkSegmentedButton(
            bitrate_frame,
            values=list(BITRATES_MAP.keys()),
            variable=self.selected_bitrate,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            selected_color=PALETTE["cyan_dim"],
            selected_hover_color=PALETTE["cyan_hover"],
            unselected_color="#181e33",
            unselected_hover_color="#242d4a",
            corner_radius=8
        )
        self.seg_bitrate.pack(side="left", fill="x", expand=True)

        # Pasta de Saída com Switch Futurístico
        dest_frame = ctk.CTkFrame(settings_card, fg_color="transparent")
        dest_frame.pack(fill="x", padx=16, pady=(8, 14))

        self.switch_custom = ctk.CTkSwitch(
            dest_frame,
            text="Definir pasta personalizada de destino (padrão: mesma pasta do vídeo)",
            variable=self.is_custom_dir,
            command=self._toggle_destination_entry,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_dim"],
            progress_color=PALETTE["cyan"],
            button_color="#ffffff",
            button_hover_color="#cbd5e1"
        )
        self.switch_custom.pack(anchor="w", pady=(0, 6))

        self.dest_box = ctk.CTkFrame(dest_frame, fg_color="transparent")
        self.dest_box.pack(fill="x")

        self.entry_dest = ctk.CTkEntry(
            self.dest_box,
            textvariable=self.output_dir,
            placeholder_text="Selecione um diretório...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#0a0c16",
            border_color=PALETTE["card_border"],
            state="disabled",
            height=32
        )
        self.entry_dest.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.btn_browse = ctk.CTkButton(
            self.dest_box,
            text="Procurar...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#1e2640",
            hover_color="#2d375a",
            text_color=PALETTE["text_bright"],
            corner_radius=8,
            width=90,
            height=32,
            state="disabled",
            command=self._browse_output_dir
        )
        self.btn_browse.pack(side="right")

        # ---------------- 4. PROGRESSO E BOTÃO DE EXECUÇÃO ----------------
        bottom_panel = ctk.CTkFrame(main_box, fg_color="transparent")
        bottom_panel.pack(fill="x")

        # Barra de Progresso Cyber
        self.progress_bar = ctk.CTkProgressBar(
            bottom_panel,
            fg_color="#151b2e",
            progress_color=PALETTE["cyan"],
            height=8,
            corner_radius=4
        )
        self.progress_bar.pack(fill="x", pady=(0, 6))
        self.progress_bar.set(0.0)

        # Labels de Status e Porcentagem
        status_row = ctk.CTkFrame(bottom_panel, fg_color="transparent")
        status_row.pack(fill="x", pady=(0, 10))

        self.lbl_status = ctk.CTkLabel(
            status_row,
            text="Pronto para processar.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=PALETTE["text_muted"]
        )
        self.lbl_status.pack(side="left")

        self.lbl_percent = ctk.CTkLabel(
            status_row,
            text="0%",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=PALETTE["cyan"]
        )
        self.lbl_percent.pack(side="right")

        # Botão Gigante de Ação Futurística
        action_row = ctk.CTkFrame(bottom_panel, fg_color="transparent")
        action_row.pack(fill="x")

        self.btn_convert = ctk.CTkButton(
            action_row,
            text="⚡ INICIAR CONVERSÃO // EXTRACT AUDIO",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            fg_color="#0284c7",
            hover_color="#0369a1",
            text_color="#ffffff",
            corner_radius=10,
            height=46,
            command=self._start_conversion_thread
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
            width=140,
            height=46,
            state="disabled",
            command=self._open_destination_folder
        )
        self.btn_open.pack(side="right")

    # ---------------- MÉTODOS DE AÇÃO ----------------

    def _select_videos(self):
        filetypes = [
            ("Arquivos de Vídeo", "*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm *.m4v *.3gp *.ts"),
            ("Todos os Arquivos", "*.*")
        ]
        files = filedialog.askopenfilenames(
            title="Selecione os vídeos para extrair áudio",
            filetypes=filetypes
        )
        if files:
            for f in files:
                f_path = str(Path(f).resolve())
                if f_path not in self.files_queue:
                    self.files_queue.append(f_path)

            self._refresh_queue_display()

    def _remove_video(self, file_path):
        if self.is_converting:
            return
        if file_path in self.files_queue:
            self.files_queue.remove(file_path)
            self._refresh_queue_display()

    def _clear_queue(self):
        if self.is_converting:
            return
        self.files_queue.clear()
        self._refresh_queue_display()
        self.progress_bar.set(0.0)
        self.lbl_percent.configure(text="0%")
        self.lbl_status.configure(text="Fila limpa. Aguardando novos vídeos.")

    def _refresh_queue_display(self):
        # Limpa widgets da scroll frame
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()

        count = len(self.files_queue)

        if count == 0:
            self.empty_label = ctk.CTkLabel(
                self.scroll_frame,
                text="◈ NENHUM VÍDEO CARREGADO ◈\nClique em '+ ADICIONAR VÍDEOS' para selecionar seus arquivos.",
                font=ctk.CTkFont(family="Consolas", size=12),
                text_color=PALETTE["text_dim"],
                justify="center"
            )
            self.empty_label.pack(pady=40)
            self.lbl_queue_stats.configure(text="0 vídeos selecionados")
            return

        total_bytes = 0
        for f_path in self.files_queue:
            p = Path(f_path)
            size_str = "0 B"
            if p.exists():
                sz = p.stat().st_size
                total_bytes += sz
                size_str = format_bytes(sz)

            # Item Row Card
            row = ctk.CTkFrame(
                self.scroll_frame,
                fg_color="#161b2e",
                corner_radius=8,
                border_width=1,
                border_color="#222b48"
            )
            row.pack(fill="x", padx=4, pady=3)

            # Ícone + Nome
            lbl_name = ctk.CTkLabel(
                row,
                text=f"🎬  {p.name}",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color=PALETTE["text_bright"],
                anchor="w"
            )
            lbl_name.pack(side="left", padx=12, pady=8, fill="x", expand=True)

            # Tamanho
            lbl_sz = ctk.CTkLabel(
                row,
                text=size_str,
                font=ctk.CTkFont(family="Consolas", size=11),
                text_color=PALETTE["cyan"],
                width=80
            )
            lbl_sz.pack(side="left", padx=6)

            # Botão remover individual
            btn_del = ctk.CTkButton(
                row,
                text="✕",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                fg_color="transparent",
                hover_color="#3b111a",
                text_color=PALETTE["danger"],
                width=30,
                height=26,
                corner_radius=6,
                command=lambda fp=f_path: self._remove_video(fp)
            )
            btn_del.pack(side="right", padx=8)

        total_size_str = format_bytes(total_bytes)
        self.lbl_queue_stats.configure(
            text=f"{count} vídeo{'s' if count > 1 else ''}  •  Total: {total_size_str}"
        )
        self.lbl_status.configure(text=f"Pronto para converter {count} vídeo(s).")

    def _toggle_destination_entry(self):
        if self.is_custom_dir.get():
            self.entry_dest.configure(state="normal")
            self.btn_browse.configure(state="normal")
            self.switch_custom.configure(text_color=PALETTE["cyan"])
        else:
            self.entry_dest.configure(state="disabled")
            self.btn_browse.configure(state="disabled")
            self.switch_custom.configure(text_color=PALETTE["text_dim"])

    def _browse_output_dir(self):
        folder = filedialog.askdirectory(title="Selecione o diretório de destino dos MP3s")
        if folder:
            self.output_dir.set(folder)

    def _open_destination_folder(self):
        folder = self.last_destination
        if not folder or not Path(folder).exists():
            return
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            subprocess.run(["xdg-open", str(folder)])

    def _start_conversion_thread(self):
        if not self.files_queue:
            messagebox.showwarning("Fila Vazia", "Por favor, adicione ao menos um vídeo antes de iniciar.")
            return

        if self.is_converting:
            return

        dest_dir = None
        if self.is_custom_dir.get():
            dest_dir = self.output_dir.get().strip()
            if not dest_dir:
                messagebox.showwarning("Destino Inválido", "Por favor, especifique uma pasta de destino válida.")
                return

        bitrate = BITRATES_MAP.get(self.selected_bitrate.get(), "320k")

        # Bloqueia botões e ativa animação
        self.is_converting = True
        self.btn_convert.configure(state="disabled", fg_color="#334155")
        self.btn_open.configure(state="disabled")
        self.badge_status.configure(text="● CONVERTING...", text_color="#38bdf8", fg_color="#075985")
        self.progress_bar.set(0.0)

        thread = threading.Thread(
            target=self._run_conversion,
            args=(list(self.files_queue), dest_dir, bitrate),
            daemon=True
        )
        thread.start()

    def _run_conversion(self, files, dest_dir, bitrate):
        total = len(files)
        successes = 0
        errors = []
        last_dir = None

        for idx, file_path in enumerate(files, start=1):
            name = Path(file_path).name
            self.lbl_status.configure(text=f"Processando [{idx}/{total}]: {name}")

            try:
                out = convert_video_to_mp3(file_path, output_path=dest_dir, bitrate=bitrate)
                last_dir = str(Path(out).parent)
                successes += 1
            except Exception as e:
                errors.append(f"{name}: {str(e)}")

            pct = idx / total
            self.progress_bar.set(pct)
            self.lbl_percent.configure(text=f"{int(pct * 100)}%")

        self.last_destination = last_dir
        self.is_converting = False

        # Restaura controles na thread principal
        self.after(0, lambda: self._conversion_finished(successes, total, errors, last_dir))

    def _conversion_finished(self, successes, total, errors, last_dir):
        self.btn_convert.configure(state="normal", fg_color="#0284c7")

        if last_dir and Path(last_dir).exists():
            self.btn_open.configure(state="normal")

        if errors:
            self.badge_status.configure(text="▲ COMPLETED WITH WARNINGS", text_color="#f59e0b", fg_color="#78350f")
            self.lbl_status.configure(text=f"Finalizado: {successes} de {total} convertidos com sucesso.")
            msg = f"{successes} de {total} arquivos convertidos com sucesso.\n\nErros:\n" + "\n".join(errors[:4])
            messagebox.showwarning("Aviso de Conversão", msg)
        else:
            self.badge_status.configure(text="✔ CONVERSION COMPLETED", text_color=PALETTE["green"], fg_color="#064e3b")
            self.lbl_status.configure(text=f"Sucesso total! {successes} arquivo(s) MP3 gerado(s).")
            messagebox.showinfo("Sucesso", f"Todos os {successes} vídeos foram convertidos com sucesso em alta qualidade!")


def main():
    app = FuturisticApp()
    app.mainloop()


if __name__ == "__main__":
    main()
