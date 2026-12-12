# To help me understand what's going on and tackle this better, even w/ heavy AI assistance
# I made it separate into dif files (plots and & eem to separate code) and be able to learn more cleanly / better

'''Read the excitation, emission, and intensity data in an EEM text export.'''

from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

import numpy as np


EEM_FILE_PATTERN = "TableHeaderData_*_EEM_RM.txt"


# AI helped write this scan model and adapt the scan-eem text-export reader.
# Bulk of work here done by me was really just making sure doc strings and typehinting provided for everything,
# but was able to try to learn some of the things, while applying concepts from class such as,
# .strip() and .split() commands along w/ if statements to pull info from text
# obviously, numpy work turning those numbers into a matrix was rlly new to me though


# AI helped me use the @dataclass decorator to create __init__ from the fields below.
# frozen=True keeps those fields from being reassigned after the scan is created.

@dataclass(frozen=True)
class EEMScan:
    '''An EEM with intensity indexed by excitation first and emission second.'''

    path: Path
    excitation_nm: np.ndarray
    emission_nm: np.ndarray
    intensity: np.ndarray
    intensity_label: str

    # AI helped me use the @property decorator so I can get the scan name
    # with scan.name instead of calling scan.name().

    @property
    def name(self) -> str:
        '''Return the sample name from the export filename.'''
        return self.path.name.removeprefix("TableHeaderData_").removesuffix("_EEM_RM.txt")

    # AI helped me use NumPy to find the requested excitation wavelength
    # and return the matching row of intensity values.

    def spectrum(self, excitation_nm: int) -> np.ndarray:
        '''Return the original intensities at one recorded excitation wavelength.'''
        matches = np.flatnonzero(np.isclose(self.excitation_nm, excitation_nm, rtol=0, atol=1e-6))
        if matches.size == 0:
            raise ValueError(f"{self.name} has no scan at {excitation_nm} nm excitation.")
        return self.intensity[matches[0]]

# AI helped me read the Duetta header and separate the alternating
# wavelength and intensity columns.

def read_eem(path: Path) -> EEMScan:
    '''reads a native Duetta export or a tab-separated EEM matrix.'''
    with path.open(encoding="utf-8-sig") as source:
        first_field = source.readline().split("\t", 1)[0].strip()
        source.seek(0)
        if first_field != "Data Name":
            return _read_matrix(path, source)

        header = [source.readline().rstrip("\r\n").split("\t") for _ in range(12)]
        # The first column is the row number. Some exports end each row with a tab.
        columns = header[3][1:]
        while columns and not columns[-1].strip():
            columns.pop()
        pair_count = len(columns) // 2
        if pair_count < 2 or columns != ["X", "Y"] * pair_count:
            raise ValueError("Expected at least two X/Y pairs in the EEM header.")

        column_count = len(columns) + 1
        axis_header = header[10]
        if axis_header[0] != "Excitation wavelength (nm)" or len(axis_header) < column_count:
            raise ValueError("The excitation wavelength header is missing or incomplete.")
        excitation_pairs = np.asarray(axis_header[1:column_count], dtype=float).reshape(-1, 2)
        if not np.isfinite(excitation_pairs).all() or not np.array_equal(
            excitation_pairs[:, 0], excitation_pairs[:, 1]
        ):
            raise ValueError("Each X/Y pair must have the same finite excitation wavelength.")

        labels = header[4][2:column_count:2]
        if len(labels) != pair_count or not labels[0] or len(set(labels)) != 1:
            raise ValueError("The intensity columns need a consistent measurement label.")
        if not source.read(1):
            raise ValueError("The file has a header but no EEM measurements.")
        source.seek(0)
        data = np.loadtxt(source, delimiter="\t", skiprows=12, usecols=range(column_count), ndmin=2)

    if data.shape[0] < 2 or not np.isfinite(data).all():
        raise ValueError("The EEM needs at least two emission rows with finite measurements.")
    emission = data[:, 1]
    if not np.all(data[:, 1::2] == emission[:, None]):
        raise ValueError("The emission grid differs between excitation columns in this file.")

    return _make_scan(path, excitation_pairs[:, 0], emission, data[:, 2::2].T, labels[0])


# AI helped read the first row and column as wavelength axes.
def _read_matrix(path: Path, source: TextIO) -> EEMScan:
    '''reads emission across the top, excitation down the left, and intensities inside.'''
    rows = []
    for line in source:
        if line.strip():
            rows.append(line.rstrip("\r\n\t"))

    if len(rows) < 3:
        raise ValueError("The EEM matrix needs a wavelength header and at least two data rows.")

    # The upper-left cell is a placeholder in a matrix export.
    header_fields = rows[0].split("\t")
    corner = header_fields[0].strip()
    if corner:
        try:
            float(corner)
        except ValueError as error:
            raise ValueError("Expected a Duetta header or a tab-separated wavelength matrix.") from error

    emission = np.asarray(header_fields[1:], dtype=float)
    footer = rows[-1].split("\t")
    # Some matrix exports end with an unlabeled row of column indices.
    if not footer[0].strip() and len(footer) == emission.size + 1:
        try:
            indices = np.asarray(footer[1:], dtype=float)
        except ValueError:
            indices = None
        if indices is not None and np.array_equal(indices, np.arange(emission.size)):
            rows.pop()

    if len(rows) < 3:
        raise ValueError("The EEM matrix needs at least two excitation rows.")
    data = np.loadtxt(rows[1:], delimiter="\t", ndmin=2)
    if emission.size < 2 or data.shape[1] != emission.size + 1:
        raise ValueError("The matrix needs one intensity column per emission wavelength.")

    return _make_scan(path, data[:, 0], emission, data[:, 1:], "Intensity")


# AI helped sort both axes while keeping the intensities aligned.
def _make_scan(
    path: Path,
    excitation: np.ndarray,
    emission: np.ndarray,
    intensity: np.ndarray,
    intensity_label: str,
) -> EEMScan:
    '''sorts the wavelengths and keeps each intensity with its original wavelength pair.'''
    if not (np.isfinite(excitation).all() and np.isfinite(emission).all() and np.isfinite(intensity).all()):
        raise ValueError("The EEM needs finite wavelengths and intensities.")

    excitation_order = np.argsort(excitation)
    emission_order = np.argsort(emission)
    excitation = excitation[excitation_order]
    emission = emission[emission_order]
    if np.any(np.diff(excitation) <= 0) or np.any(np.diff(emission) <= 0):
        raise ValueError("Excitation and emission wavelengths must be unique on each axis.")
    intensity = intensity[np.ix_(excitation_order, emission_order)]
    return EEMScan(path, excitation, emission, intensity, intensity_label)
