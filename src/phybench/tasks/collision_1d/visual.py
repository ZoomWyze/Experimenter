"""Calibrated raster instruments for the one-dimensional collision visual track."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont


BACKGROUND = (9, 17, 29)
PANEL = (20, 33, 49)
GRID = (75, 96, 119)
TEXT = (232, 240, 248)
MUTED = (157, 176, 198)
BLUE = (62, 190, 255)
AMBER = (255, 184, 72)
GREEN = (91, 220, 151)
RED = (247, 91, 105)
CYAN = (66, 220, 206)

# Collision panels use contact-relative time. The slowest legal cart can take
# about ten seconds to cross a gate pair, while this symmetric window retains
# enough pixel resolution to separate the fastest pair.
TIME_MIN_S = -5.5
TIME_MAX_S = 5.5
TIMELINE_LEFT = 220
TIMELINE_RIGHT = 3060


def _font(size: int, *, bold: bool = False):
    from phybench.labkit.textures import font
    return font(size, bold=bold)


def _save(image: Image.Image, destination: str | Path) -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path


def _time_x(value: float) -> float:
    return TIMELINE_LEFT + (float(value) - TIME_MIN_S) / (TIME_MAX_S - TIME_MIN_S) * (TIMELINE_RIGHT - TIMELINE_LEFT)


def _x_time(value: float) -> float:
    return TIME_MIN_S + (float(value) - TIMELINE_LEFT) / (TIMELINE_RIGHT - TIMELINE_LEFT) * (TIME_MAX_S - TIME_MIN_S)


def _digital_time(draw, x, y, value):
    """Visible instrument display in seconds, read back from raster glyphs."""
    for index, character in enumerate(f"{value:+.6f}"):
        draw.text((x + index*18, y), character, fill=TEXT, font=_font(22))


def _read_digital_time(pixels, x, y):
    alphabet = "+-.0123456789"
    templates = []
    for character in alphabet:
        tile = Image.new("RGB", (18, 28), PANEL)
        ImageDraw.Draw(tile).text((0, 0), character, fill=TEXT, font=_font(22))
        templates.append(np.asarray(tile).astype(float))
    text = ""
    for index in range(9):
        tile = pixels[y:y+28, x+18*index:x+18*(index+1)].astype(float)
        errors = [float(np.mean((tile-template)**2)) for template in templates]
        if min(errors) > 100:
            raise ValueError("photogate digital timestamp is unreadable")
        text += alphabet[int(np.argmin(errors))]
    return float(text)


def mass_position_px(measured_mass_kg, nominal_mass_g):
    """Magnified gram scale: +/-20 g, 2 g minor divisions."""
    return 200. + (float(measured_mass_kg)*1000. - (float(nominal_mass_g)-20.))/40.*1200.

def render_mass_calibration_png(destination, *, mass_g, measured_mass_kg, capture_index):
    image=Image.new("RGB",(1600,1000),BACKGROUND);draw=ImageDraw.Draw(image)
    draw.text((60,50),f"MASS SCALE | reading {capture_index}",font=_font(48,bold=True),fill=TEXT)
    draw.text((60,140),"Magnified scale | grams | minor division 2 g",font=_font(36),fill=TEXT)
    y=520
    draw.line((200,y,1400,y),fill=GRID,width=6)
    for offset in range(-20,21,2):
        grams=mass_g+offset;x=mass_position_px(grams/1000.,mass_g)
        draw.line((x,y-22,x,y+22),fill=TEXT,width=3)
        if offset%10==0:draw.text((x-30,y+55),str(grams),font=_font(32),fill=TEXT)
    pointer=mass_position_px(measured_mass_kg,mass_g)
    draw.line((pointer,y-160,pointer,y+8),fill=CYAN,width=8)
    draw.polygon([(pointer,y+8),(pointer-18,y-25),(pointer+18,y-25)],fill=CYAN)
    return _save(image,destination)




def coast_position_px(velocity, lower, upper):
    """Displayed velocity maps linearly onto a signed calibrated vertical axis."""
    return 800. - (float(velocity)-lower)/(upper-lower)*600.

def render_coast_png(destination, *, samples, mass_g, initial_velocity_m_s, capture_index):
    image=Image.new("RGB",(1600,1000),BACKGROUND);draw=ImageDraw.Draw(image)
    draw.text((50,30),f"COAST CALIBRATION | reading {capture_index}",font=_font(44,bold=True),fill=TEXT)
    draw.text((50,105),f"Load {mass_g} g | velocity in m/s | time in s | minor division 0.01 m/s",font=_font(29),fill=TEXT)
    lower=math.floor(min(s['velocity_m_s'] for s in samples)*100)/100-.01
    upper=math.ceil(max(s['velocity_m_s'] for s in samples)*100)/100+.01
    duration=samples[-1]['t_s']
    for index in range(round((upper-lower)/.01)+1):
        v=lower+index*.01;y=coast_position_px(v,lower,upper)
        draw.line((200,y,1480,y),fill=GRID,width=1)
        draw.text((45,y-16),f"{v:+.2f}",font=_font(25),fill=TEXT)
    for index,row in enumerate(samples):
        x=200+row['t_s']/duration*1280;y=coast_position_px(row['velocity_m_s'],lower,upper)
        draw.ellipse((x-7,y-7,x+7,y+7),fill=BLUE)
        draw.text((x-12,835),str(index),font=_font(25),fill=TEXT)
    draw.text((55,905),f"Samples 0-11, equally spaced over {duration:.3f} s",font=_font(32),fill=TEXT)
    return _save(image,destination)
