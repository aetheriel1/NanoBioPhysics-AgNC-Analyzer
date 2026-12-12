'''Connects the AgNC Analysis Suite form to the EEM reader and plots.'''

from pathlib import Path

from PyQt6.QtWidgets import *
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from eem import EEM_FILE_PATTERN, EEMScan, read_eem
# AI helped write the stylesheet in the Designer form (for good aesthetics), general widgets learned by me and placed appropriately
from gui import *
from plots import MAP_FIGURE_SIZE, draw_eem, draw_overlay, save_png


class Logic(QMainWindow, Ui_MainWindow):
    '''Show the workspace and respond to actions on the two analysis tabs.'''

    def __init__(self) -> None:
        '''sets up the designer form and connects the buttons.'''
        super().__init__()
        self.setupUi(self)
        self.setWindowTitle("AgNC Analysis Suite")
        self.scans: list[EEMScan] = []

        # AI helped embed Matplotlib canvases inside the Designer layouts.
        self.map_canvas = FigureCanvasQTAgg(Figure(figsize=MAP_FIGURE_SIZE, layout="compressed"))
        self.overlay_canvas = FigureCanvasQTAgg(Figure(layout="constrained"))
        self.map_plot_layout.addWidget(self.map_canvas)
        self.overlay_plot_layout.addWidget(self.overlay_canvas)
        self.map_canvas.hide()
        self.clear_overlay()
        self.button_export_maps.setEnabled(False)
        self.button_plot_overlay.setEnabled(False)

        self.button_load_folder.clicked.connect(self.load_folder)
        self.list_scans.currentRowChanged.connect(self.preview_scan)
        self.button_export_maps.clicked.connect(self.export_maps)
        self.button_plot_overlay.clicked.connect(self.plot_overlay)
        self.button_export_overlay.clicked.connect(self.export_spectrum)
        self.combo_reference_scan.currentIndexChanged.connect(self.clear_overlay)
        self.combo_comparison_scan.currentIndexChanged.connect(self.clear_overlay)
        self.spin_excitation.valueChanged.connect(self.clear_overlay)

    # AI helped with the folder picker, filename matching, and loading the scans (learning pathlib & more)
    def load_folder(self) -> None:
        '''Open matching text exports and populate the scan list and selectors.'''
        folder_path = QFileDialog.getExistingDirectory(self, "Select an EEM folder")
        if not folder_path:
            return

        folder = Path(folder_path)
        try:
            scan_paths = sorted(
                path
                for path in folder.iterdir()
                if path.match(EEM_FILE_PATTERN) and path.is_file()
            )
        except OSError as error:
            QMessageBox.warning(self, "Could not read folder", str(error))
            return
        if not scan_paths:
            QMessageBox.information(self, "No EEM scans found", f"Choose a folder with {EEM_FILE_PATTERN} files.")
            return

        scans: list[EEMScan] = []
        errors: list[str] = []
        for path in scan_paths:
            try:
                scans.append(read_eem(path))
            except (OSError, ValueError) as error:
                errors.append(f"{path.name}: {error}")
        if not scans:
            QMessageBox.warning(self, "No scans could be read", "\n".join(errors[:5]))
            return

        self.scans = scans
        # AI helped pick shared wavelength limits for comparable maps.
        self.emission_limits = (
            min(float(scan.emission_nm[0]) for scan in scans),
            max(float(scan.emission_nm[-1]) for scan in scans),
        )
        self.excitation_limits = (
            min(float(scan.excitation_nm[0]) for scan in scans),
            max(float(scan.excitation_nm[-1]) for scan in scans),
        )
        names = [scan.name for scan in scans]
        self.list_scans.clear()
        self.list_scans.addItems(names)
        self.label_folder.setText(folder.name or str(folder))
        self.label_scan_count.setText(f"Scans loaded: {len(scans)}")
        for selector in (self.combo_reference_scan, self.combo_comparison_scan):
            selector.clear()
            selector.addItems(names)
        self.combo_reference_scan.setCurrentIndex(0)
        self.combo_comparison_scan.setCurrentIndex(min(1, len(scans) - 1))
        self.clear_overlay()
        self.button_plot_overlay.setEnabled(len(scans) > 1)
        self.button_export_maps.setEnabled(True)
        self.list_scans.setCurrentRow(0)
        if errors:
            QMessageBox.warning(self, f"Skipped {len(errors)} unreadable files", "\n".join(errors[:5]))

    def preview_scan(self, row: int) -> None:
        '''Draws the selected EEM using the wavelength limits for the whole folder.'''
        if row < 0:
            self.map_canvas.hide()
            self.label_map_placeholder.show()
            return
        draw_eem(self.map_canvas.figure, self.scans[row], self.emission_limits, self.excitation_limits)
        self.label_map_placeholder.hide()
        self.map_canvas.show()
        self.map_canvas.draw_idle()

    # AI helped use the folder dialog and export each scan with shared settings.
    def export_maps(self) -> None:
        '''Write one PNG per loaded scan with the same axes and color scale.'''
        folder_path = QFileDialog.getExistingDirectory(self, "Export All Maps")
        if not folder_path:
            return
        destinations = [Path(folder_path) / f"{scan.name}.png" for scan in self.scans]
        if any(path.exists() for path in destinations):
            answer = QMessageBox.question(
                self, "Replace existing PNGs?", "Some map files already exist in this folder. Replace them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        figure = Figure(figsize=MAP_FIGURE_SIZE, layout="compressed")
        saved = 0
        try:
            for scan, destination in zip(self.scans, destinations, strict=True):
                draw_eem(figure, scan, self.emission_limits, self.excitation_limits)
                save_png(figure, destination)
                saved += 1
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Map export stopped", f"Saved {saved} of {len(self.scans)} maps.\n\n{error}")
            return
        QMessageBox.information(self, "Maps exported", f"Saved {saved} PNG files in {folder_path}.")

    def clear_overlay(self) -> None:
        '''Clear the preview when the scans or excitation choice changes.'''
        self.overlay_canvas.hide()
        self.label_overlay_placeholder.show()
        self.button_export_overlay.setEnabled(False)

    # Already knew how to check what user selected and show an error,
    # , but still had AI check it and help w/ using exc. wavelength to pull spectrum out of each scan
    def plot_overlay(self) -> None:
        '''Plot two selected emission spectra at the chosen excitation wavelength.'''
        reference = self.combo_reference_scan.currentIndex()
        comparison = self.combo_comparison_scan.currentIndex()
        if reference < 0 or comparison < 0 or reference == comparison:
            QMessageBox.warning(self, "Choose two scans", "Select two different scan files to compare.")
            return
        # AI helped connect the requested excitation to the spectrum lookup and plot.
        try:
            draw_overlay(
                self.overlay_canvas.figure, self.scans[reference],
                self.scans[comparison], self.spin_excitation.value(),
            )
        except ValueError as error:
            QMessageBox.warning(self, "Could not plot the overlay", str(error))
            return
        self.label_overlay_placeholder.hide()
        self.overlay_canvas.show()
        self.overlay_canvas.draw_idle()
        self.button_export_overlay.setEnabled(True)

    # AI helped use the save dialog and export the plotted figure as a PNG.
    def export_spectrum(self) -> None:
        '''Save the currently displayed spectrum overlay as a PNG.'''
        dialog = QFileDialog(self, "Export Spectrum")
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter("PNG images (*.png)")
        dialog.setDefaultSuffix("png")
        dialog.selectFile(f"spectrum-{self.spin_excitation.value()}nm.png")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        destination = Path(dialog.selectedFiles()[0])
        if destination.suffix.lower() != ".png":
            QMessageBox.warning(self, "Choose a PNG filename", "End the filename with .png.")
            return
        try:
            save_png(self.overlay_canvas.figure, destination)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Could not export spectrum", str(error))
            return
        QMessageBox.information(self, "Spectrum exported", f"Saved {destination.name}.")
