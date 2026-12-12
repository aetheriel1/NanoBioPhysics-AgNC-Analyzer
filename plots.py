# To help me understand what's going on and tackle this better, even w/ heavy AI assistance
# I made it separate into dif files (plots and & eem to separate code) and be able to learn more cleanly / better

'''draws fluorescence maps and overlays and save them as PNG figures.'''

from pathlib import Path
from tempfile import NamedTemporaryFile
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.figure import Figure
from eem import EEMScan


# AI helped write the Matplotlib rendering and export code. the seven colors
# come from the saved MagicPlot palette in what i always use in my own processing of the data (manual)
MAP_MIN = 15
MAP_MAX = 200
MAP_FIGURE_SIZE = (9, 6.75)
# height divided by width of the plot box in the reference MagicPlot mC8 PNG.
MAP_BOX_ASPECT = 1140 / 1234
MAP_COLORS = LinearSegmentedColormap.from_list(
    "CACA EEM", ["#000000", "#0084D1", "#83CAFF", "#D9FF19", "#EEBF00", "#FF420E", "#660000"]
).with_extremes(over="white")

#ai assisted to figure out how to draw eems

def draw_eem(
    figure: Figure,
    scan: EEMScan,
    emission_limits: tuple[float, float],
    excitation_limits: tuple[float, float],
) -> None:
    '''Draw the scan with the reference plot shape and shared wavelength limits.'''
    figure.clear()
    axes = figure.subplots()
    axes.set_box_aspect(MAP_BOX_ASPECT)
    # clamps the bottom of the display scale on a copy for LogNorm, a setting i use. the scan
    # retains its full intensity values for the spectrum overlay.
    colors = axes.pcolormesh(
        scan.emission_nm,
        scan.excitation_nm,
        np.maximum(scan.intensity, MAP_MIN),
        shading="auto",
        cmap=MAP_COLORS,
        norm=LogNorm(vmin=MAP_MIN, vmax=MAP_MAX, clip=False),
    )
    axes.set(
        title=scan.name,
        xlabel="Emission wavelength (nm)",
        ylabel="Excitation wavelength (nm)",
        xlim=emission_limits,
        ylim=excitation_limits,
    )
    colorbar = figure.colorbar(
        colors, ax=axes, label=scan.intensity_label, extend="max", pad=0.03,
        ticks=[MAP_MIN, 25, 50, 100, MAP_MAX], format="%g",
    )
    colorbar.minorticks_off()

# AI assisted to plot the emission spectrums correctly

def draw_overlay(figure: Figure, reference: EEMScan, comparison: EEMScan, excitation_nm: int) -> None:
    '''Plots two emission traces at the same recorded excitation wavelength.'''
    if reference.intensity_label != comparison.intensity_label:
        raise ValueError("Choose scans with the same intensity units.")
    reference_values = reference.spectrum(excitation_nm)
    comparison_values = comparison.spectrum(excitation_nm)

    figure.clear()
    axes = figure.subplots()
    axes.plot(reference.emission_nm, reference_values, label=reference.name, color="#205E76", linewidth=2)
    axes.plot(comparison.emission_nm, comparison_values, label=comparison.name, color="#BC5022", linewidth=2)
    axes.set(
        title=f"Emission spectra at {excitation_nm} nm excitation",
        xlabel="Emission wavelength (nm)",
        ylabel=reference.intensity_label,
    )
    axes.legend(frameon=False)
    axes.grid(alpha=0.22)

# AI - assisted to learn commands required for saving file where you'd like in your computer.

def save_png(figure: Figure, destination: Path) -> None:
    '''Save a complete PNG before replacing an existing file at the destination.'''
    temporary_path = None
    try:
        with NamedTemporaryFile(dir=destination.parent, suffix=".png", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            figure.savefig(temporary, format="png", dpi=200, facecolor="white")
        temporary_path.replace(destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
