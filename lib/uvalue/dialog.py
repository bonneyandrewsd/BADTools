# -*- coding: utf-8 -*-
"""The U-Value window: one live window (spec docs/superpowers/specs/2026-12-01-u-value-design.md).

Everything shown comes from model.evaluate(); this file only draws it and handles clicks.
Rows are built in code (no WPF data binding to IronPython objects, as in param.dialog).
"""
import datetime
import os

from pyrevit import forms
from System.Windows import (FontWeights, GridLength, HorizontalAlignment, TextAlignment, Thickness,
                            VerticalAlignment, Visibility)
from System.Windows.Controls import (Border, ComboBox, ComboBoxItem, Grid, GridSplitter, Orientation, RowDefinition,
                                     StackPanel, TextBlock, TextBox)
from System.Windows.Documents import Run

import bonneytools
from bonneytools import theme, winsize
from uvalue import data, model, revit_io, targets

XAML = os.path.join(os.path.dirname(__file__), "UValueWindow.xaml")
_ICONS = os.path.join(bonneytools.EXT_ROOT, "BAD Tools.tab", "Fabric.panel", "UValue.pushbutton")

BUILDING = [("dwelling", u"Dwelling"), ("residential", u"Residential or institutional (student, care, hospital)"),
            ("other", u"Other building")]
WORK = [("new", u"New building"), ("new_element", u"Extension or new element"),
        ("renovated", u"Renovating an existing element")]
HEIGHT = [("under_11", u"Under 11 m"), ("11_18", u"11-18 m"), ("18_plus", u"18 m and over")]
KINDS = [("solid", u"Solid layer"), ("air_unvent", u"Air gap, unventilated"), ("air_slight", u"Air gap, slightly ventilated"),
         ("air_vent", u"Air gap, well ventilated"), ("roof_space", u"Roof space (ventilated loft)"),
         ("lining_dabs", u"Lining on dabs"), ("lining_battens", u"Lining on battens"),
         ("between_timber", u"Insulation between timber")]
INS_LAYER = [("insulation", u"Insulation (continuous)"), ("between_timber", u"Insulation between timber")]
INS_KINDS = [("pir", u"PIR"), ("glass_wool", u"Glass wool"), ("stone_wool", u"Stone wool")]
DEFAULTS = {"building": "dwelling", "work": "new", "height": "under_11", "regs": "auto", "sub": None}
AIR = model.AIR


def _num(text):
    try:
        v = float((text or u"").replace(u",", u"."))
        return v if v > 0 else None
    except ValueError:
        return None


def _guess_kind(name):
    low = (name or u"").lower()
    if any(w in low for w in ("rock", "stone")):
        return "stone_wool"
    if any(w in low for w in ("glass", "mineral", "wool", "fibre", "quilt", "batt")):
        return "glass_wool"
    return "pir"


class UValueWindow(forms.WPFWindow):
    def __init__(self, uidoc):
        forms.WPFWindow.__init__(self, theme.load(XAML, _ICONS), literal_string=True)
        self.uidoc, self.doc = uidoc, uidoc.Document
        self.lib = data.load()
        self.today = datetime.date.today()
        self._busy = True
        saved = {}
        try:
            saved = revit_io.load_choices(self.doc.ProjectInformation).get("settings", {})
        except Exception:
            pass  # unreadable saved settings: start from the defaults
        self.settings = dict(DEFAULTS, **saved)
        self._saved = dict(self.settings)
        self._fill(self.building_box, BUILDING, self.settings["building"])
        self._fill(self.work_box, WORK, self.settings["work"])
        self._fill(self.height_box, HEIGHT, self.settings["height"])
        ed = targets.edition_for(self.today, self.lib["regulations"])
        self._fill(self.regs_box, [("auto", u"Automatic (AD L {})".format(ed)), ("2021", u"AD L 2021"),
                                   ("2026", u"AD L 2026")], self.settings["regs"])
        self._busy = False
        self.type_elem, self.ok = None, True
        picked = self._selected_type()
        if picked is not None:
            self.load_type(picked)
        elif not self._choose():
            self.ok = False
        winsize.remember(self, "uvalue")

    # ---- small builders ------------------------------------------------------------------------------
    def _fill(self, box, pairs, current, default_first=True):
        box.Items.Clear()
        for key, label in pairs:
            item = ComboBoxItem()
            item.Content, item.Tag = label, key
            box.Items.Add(item)
            if key == current:
                box.SelectedItem = item
        if default_first and box.SelectedItem is None and box.Items.Count:
            box.SelectedIndex = 0

    def _tb(self, text, style="Cell", muted=False):
        t = TextBlock()
        t.Text = text
        t.Style = self.FindResource(style)
        if muted:
            t.SetResourceReference(TextBlock.ForegroundProperty, "Muted")
        return t

    def _put(self, el, row, col, span=1):
        Grid.SetRow(el, row)
        Grid.SetColumn(el, col)
        Grid.SetColumnSpan(el, span)
        self.layers_grid.Children.Add(el)

    def _combo(self, pairs, current, handler, width=None):
        c = ComboBox()
        self._fill(c, pairs, current)
        c.Margin = Thickness(6, 0, 6, 0)
        c.VerticalAlignment = VerticalAlignment.Center
        if width:
            c.Width = width
        c.SelectionChanged += handler
        return c

    def _box(self, text, handler, width=64):
        b = TextBox()
        b.Text = text
        b.Width = width
        b.Margin = Thickness(10, 0, 10, 0)
        b.VerticalAlignment = VerticalAlignment.Center
        b.HorizontalAlignment = HorizontalAlignment.Right
        b.TextAlignment = TextAlignment.Right
        b.TextChanged += handler
        return b

    # ---- what's being calculated -----------------------------------------------------------------------
    def _selected_type(self):
        for eid in self.uidoc.Selection.GetElementIds():
            t = self.doc.GetElement(self.doc.GetElement(eid).GetTypeId())
            if t is not None and revit_io.element_of(t):
                return t
        return None

    def _choose(self):
        options = dict(revit_io.all_types(self.doc))
        presets = dict((u"Start blank: " + p["name"], p) for p in self.lib["presets"]["presets"])
        names = sorted(options) + sorted(presets)
        picked = forms.SelectFromList.show(names, title="U-Value: choose a type", button_name="Open")
        if not picked:
            return False
        if picked in options:
            self.load_type(options[picked])
        else:
            self.load_preset(presets[picked])
        return True

    def load_type(self, t):
        self.type_elem = t
        self.element, self.layers = revit_io.read_type(t, self.lib)
        saved = revit_io.load_choices(t)
        found = revit_io.saved_ins(self.layers, saved)
        ins = [found] if found is not None else []
        if not ins:
            ins = sorted((n for n, l in enumerate(self.layers) if l["kind"] in ("insulation", "between_timber")),
                         key=lambda n: -(self.layers[n]["mm"] or 0))
        self.ins = ins[0] if ins else None
        self.external = revit_io.is_external(t)
        use = revit_io.usage(self.doc, t)
        self.type_text.Text = revit_io.type_name(t)
        self.type_sub.Text = u"{} type · {} in the model".format(t.Category.Name, use["count"] or u"none placed")
        self._start_product(saved)
        self.update_button.IsEnabled = True
        self.footer_text.Text = u"Only the insulation layer changes. Revit's Undo puts it back."
        self.build_rows()

    def load_preset(self, p):
        self.type_elem = None
        self.element = p["element"]
        self.layers, self.ins = model.preset_layers(p, self.lib)
        self.external = self.element == "wall"
        self.type_text.Text = p["name"]
        self.type_sub.Text = u"Starter build-up (not in the model)"
        self._start_product({})
        self.update_button.IsEnabled = False
        self.footer_text.Text = u"Blank build-ups can't be saved to Revit. Choose a type to update it."
        self.build_rows()

    def _start_product(self, saved):
        self.ins_kind = saved.get("ins_kind") or (
            _guess_kind(self.layers[self.ins].get("material")) if self.ins is not None else "pir")
        self.product_name = saved.get("product")

    def _apps(self):
        return model.application(self.element, self.layers, self.ins, self.settings.get("sub"))

    def _product(self):
        if self.ins is None:
            return None
        found = model.products(self.ins_kind, self._apps(), self.lib)
        match = [p for p in found if p["name"] == self.product_name]
        return match[0] if match else (found[0] if found else None)

    # ---- the layer table ---------------------------------------------------------------------------------
    def build_rows(self):
        self._busy = True
        g = self.layers_grid
        g.Children.Clear()
        g.RowDefinitions.Clear()
        self.r_cells, self.lam_cells = {}, {}

        def add_row(height):
            rd = RowDefinition()
            rd.Height = GridLength(height)
            g.RowDefinitions.Add(rd)
            return g.RowDefinitions.Count - 1

        r = add_row(30)
        head = Border()
        head.SetResourceReference(Border.BackgroundProperty, "Surface")
        self._put(head, r, 0, 6)
        for c, text in enumerate((u"Layer (outside to inside)", u"Kind", u"Thickness mm", u"λ W/mK", u"R m²K/W", u"Source")):
            self._put(self._tb(text, "Head"), r, c)
        for c in range(5):   # drag lines in the heading resize the whole table (one Grid)
            grip = GridSplitter()
            grip.Style = self.FindResource("ColumnGrip")
            self._put(grip, r, c)

        def line(row, highlight=False):
            b = Border()
            b.SetResourceReference(Border.BorderBrushProperty, "Border")
            b.BorderThickness = Thickness(0, 1, 0, 0)
            if highlight:
                b.SetResourceReference(Border.BackgroundProperty, "AccentSoft")
            self._put(b, row, 0, 6)

        r = add_row(32)
        line(r)
        self._put(self._tb(u"Outside surface"), r, 0)
        self._put(self._tb(u"Air film", muted=True), r, 1)
        self.r_cells["rse"] = self._tb(u"", "Num")
        self._put(self.r_cells["rse"], r, 4)
        self._put(self._tb(u"ISO 6946", muted=True), r, 5)

        for n, layer in enumerate(self.layers):
            is_ins = n == self.ins
            r = add_row(44 if is_ins else 32)
            line(r, is_ins)
            if is_ins:
                sp = StackPanel()
                sp.Orientation = Orientation.Horizontal
                sp.Margin = Thickness(4, 0, 4, 0)
                sp.Children.Add(self._combo(INS_KINDS, self.ins_kind, self.ins_kind_changed, 92))
                products = model.products(self.ins_kind, self._apps(), self.lib)
                current = self._product()
                self.product_box = self._combo([(p["name"], p["name"]) for p in products],
                                               current["name"] if current else None, self.product_changed, 180)
                sp.Children.Add(self.product_box)
                self._put(sp, r, 0)
                self._put(self._combo(INS_LAYER, layer["kind"], self.layer_kind_changed), r, 1)
                self._put(self._box(u"{:g}".format(layer["mm"] or 0), self.thickness_changed), r, 2)
                self.lam_cells[n] = self._tb(u"", "Num")
                self._put(self.lam_cells[n], r, 3)
            else:
                name = self._tb(layer["name"])
                name.ToolTip = layer.get("material") or layer["name"]
                self._put(name, r, 0)
                kinds = KINDS if layer["kind"] != "insulation" else KINDS + [("insulation", u"Insulation (continuous)")]
                self._put(self._combo(kinds, layer["kind"], lambda s, a, i=n: self.kind_changed(i, s)), r, 1)
                self._put(self._tb(u"{:g}".format(layer["mm"] or 0), "Num"), r, 2)
                if layer["kind"] not in AIR:
                    box = self._box(u"{:g}".format(layer["lambda"]) if layer.get("lambda") else u"",
                                    lambda s, a, i=n: self.lambda_changed(i, s), 56)
                    if not layer.get("lambda"):
                        box.ToolTip = u"No λ for this material: type it from the product data sheet"
                    self._put(box, r, 3)
            self.r_cells[n] = self._tb(u"", "Num")
            self._put(self.r_cells[n], r, 4)
            src = self._tb(layer.get("source") or u"", muted=True)
            self._put(src, r, 5)
            layer["_src_cell"] = src

        r = add_row(32)
        line(r)
        self._put(self._tb(u"Inside surface"), r, 0)
        self._put(self._tb(u"Air film", muted=True), r, 1)
        self.r_cells["rsi"] = self._tb(u"", "Num")
        self._put(self.r_cells["rsi"], r, 4)
        self._put(self._tb(u"ISO 6946", muted=True), r, 5)
        self._busy = False
        self.recalc()

    # ---- events ------------------------------------------------------------------------------------------
    def settings_changed(self, sender, args):
        if self._busy:
            return
        for key, box in (("building", self.building_box), ("work", self.work_box), ("height", self.height_box),
                         ("regs", self.regs_box), ("sub", self.sub_box)):
            if box.SelectedItem is not None:
                self.settings[key] = box.SelectedItem.Tag
        self.build_rows()  # the product list depends on the roof sub-case

    def choose_type(self, sender, args):
        self._choose()

    def ins_kind_changed(self, sender, args):
        if not self._busy:
            self.ins_kind, self.product_name = sender.SelectedItem.Tag, None
            self.build_rows()

    def product_changed(self, sender, args):
        if not self._busy and sender.SelectedItem is not None:
            self.product_name = sender.SelectedItem.Tag
            self.recalc()

    def layer_kind_changed(self, sender, args):
        if not self._busy:
            self.layers[self.ins]["kind"] = sender.SelectedItem.Tag
            self.build_rows()

    def kind_changed(self, i, sender):
        if not self._busy:
            self.layers[i]["kind"] = sender.SelectedItem.Tag
            self.build_rows()

    def thickness_changed(self, sender, args):
        if not self._busy:
            self.layers[self.ins]["mm"] = _num(sender.Text) or 0
            self.recalc()

    def lambda_changed(self, i, sender):
        if not self._busy:
            self.layers[i]["lambda"] = _num(sender.Text)
            self.layers[i]["source"] = u"Typed"
            self.layers[i]["_src_cell"].Text = u"Typed"
            self.recalc()

    def toggle_details(self, sender, args):
        self.details_box.Visibility = Visibility.Visible if self.details_toggle.IsChecked else Visibility.Collapsed

    # ---- results -----------------------------------------------------------------------------------------
    def recalc(self):
        self._sub_strip()  # first: it decides settings["sub"], which evaluate() reads
        product = self._product()
        layers = [dict((k, v) for k, v in l.items() if not k.startswith("_")) for l in self.layers]
        res = model.evaluate(layers, self.ins, product, self.element, self.settings, self.lib, self.today, self.external)
        cond = self.lib["conditions"]
        vent = any(l["kind"] == "air_vent" for l in layers)
        rsi = cond["surfaces"]["rsi"][self.element]
        self.r_cells["rse"].Text = u"{:.2f}".format(rsi if vent else cond["surfaces"]["rse"])
        self.r_cells["rsi"].Text = u"{:.2f}".format(rsi)
        rows = res.get("rows") or [0] * len(self.layers)  # no U (a λ missing): blank, not last time's values
        for n, rr in enumerate(rows):
            self.r_cells[n].Text = u"{:.2f}".format(rr) if rr else u""
        if self.ins is not None and product is not None and self.ins in self.lam_cells:
            self.lam_cells[self.ins].Text = u"{:g}".format(data.lambda_at(product, self.layers[self.ins]["mm"] or 0))
            self.layers[self.ins]["_src_cell"].Text = product["maker"]

        self.u_text.Text = res["u_text"]
        self.verdict_text.Text = res["verdict"]
        colour = "Muted" if res["pass"] is None else ("Success" if res["pass"] else "Danger")
        self.verdict_text.SetResourceReference(TextBlock.ForegroundProperty, colour)
        self.target_text.Text = res["target_text"]
        self._runs(self.thick_text, res["thick"][0], res["thick"][1])
        ok, head, detail = res["cond"]
        self.cond_glyph.Text = u"" if ok else u""
        self.cond_glyph.SetResourceReference(TextBlock.ForegroundProperty, "Success" if ok else "WarnText")
        self._runs(self.cond_text, head, detail)
        level, head, detail = res["fire"]
        self.fire_row.Visibility = Visibility.Visible if head else Visibility.Collapsed
        self.fire_glyph.Text = u"" if level == "info" else u""
        self.fire_glyph.SetResourceReference(TextBlock.ForegroundProperty,
                                             {"info": "Muted", "warn": "WarnText", "stop": "Danger"}[level])
        self._runs(self.fire_text, head, detail, None if level == "info" else ("WarnText" if level == "warn" else "Danger"))
        self.notes_text.Text = u"\n".join(res["notes"])
        self.notes_text.Visibility = Visibility.Visible if res["notes"] else Visibility.Collapsed
        self.details_box.Text = res["details"]
        if self.type_elem is not None:
            self.update_button.IsEnabled = (res["u"] is not None and self.ins is not None
                                            and (self.layers[self.ins]["mm"] or 0) > 0)

    def _runs(self, tb, head, detail, head_colour=None):
        tb.Inlines.Clear()
        bold = Run(head)
        bold.FontWeight = FontWeights.SemiBold
        if head_colour:
            bold.SetResourceReference(Run.ForegroundProperty, head_colour)
        tb.Inlines.Add(bold)
        tb.Inlines.Add(Run(detail))

    def _sub_strip(self):
        """Show the roof sub-case choice only when the table splits roofs (walls are worked out from the layers)."""
        regs = self.lib["regulations"]
        ed = targets.edition_for(self.today, regs) if self.settings["regs"] == "auto" else self.settings["regs"]
        options = [o for o in targets.needs_sub(regs, ed, self.settings["building"], self.settings["work"], self.element)
                   if not o.startswith("wall_")]
        self.sub_panel.Visibility = Visibility.Visible if options else Visibility.Collapsed
        if options and [i.Tag for i in self.sub_box.Items] != options:
            # No pre-selection: the user says flat or pitched, never a silent default (results say "Choose...").
            self._busy = True
            self._fill(self.sub_box, [(o, model.SUB_LABELS[o]) for o in options], self.settings.get("sub"),
                       default_first=False)
            self.settings["sub"] = self.sub_box.SelectedItem.Tag if self.sub_box.SelectedItem is not None else None
            self._busy = False

    # ---- Update and Close -----------------------------------------------------------------------------------
    def _type_choices(self, product):
        keep = ("kind", "bridge", "air_gap_level")
        layers = {}
        for l in self.layers:
            entry = dict((k, l[k]) for k in keep if l.get(k) is not None)
            entry["material"] = l["material"]  # entries only apply while the layer keeps this material
            if l.get("source") == u"Typed":
                entry["lambda"], entry["source"] = l["lambda"], u"Typed"
            layers[str(l["revit_index"])] = entry
        ins = self.layers[self.ins]
        # The insulation layer's material may change to the product's name in this same update.
        named = product["name"] if product and product["maker"] != "Generic" else ins["material"]
        layers[str(ins["revit_index"])]["material"] = named
        return {"layers": layers, "ins": ins["revit_index"], "ins_material": named, "ins_kind": self.ins_kind,
                "product": product["name"] if product else None}

    def update(self, sender, args):
        if self.type_elem is None or self.ins is None:
            return
        layer, product = self.layers[self.ins], self._product()
        use = revit_io.usage(self.doc, self.type_elem)
        new_name = None
        if use["count"]:
            lines = u"\n".join(u"  {} {}".format(n, label) for label, n in use["groups"])
            choice = forms.alert(
                u"{} placed in the model use this type. If its insulation gets thicker:\n{}\n\n"
                u"Update this type, or save the new build-up as a new type to swap them over later?".format(
                    use["count"], lines),
                title="U-Value", options=["Update this type", "Save as new type", "Cancel"])
            if choice not in ("Update this type", "Save as new type"):
                return
            if choice == "Save as new type":
                suggestion = u"{}_{:g} {}".format(revit_io.type_name(self.type_elem), layer["mm"],
                                                  product["name"] if product else u"insulation")
                new_name = forms.ask_for_string(default=suggestion, prompt="Name for the new type", title="U-Value")
                if not new_name:
                    return
        named = product if product and product["maker"] != "Generic" else None
        try:
            changed = revit_io.update_type(self.doc, self.type_elem, layer["revit_index"], layer["mm"],
                                           named["name"] if named else None, new_name, self._type_choices(product))
        except Exception as ex:  # e.g. the name is taken, or the type is borrowed: keep the window open
            forms.alert(u"Revit didn't accept the change, so nothing was changed.\n\nRevit said: {}".format(ex),
                        title="U-Value")
            return
        self.load_type(changed)
        self.footer_text.Text = u"Updated {}. Ctrl+Z in Revit undoes it.".format(revit_io.type_name(changed))

    def close(self, sender, args):
        if self.settings != self._saved:
            try:
                revit_io.save_choices(self.doc, self.doc.ProjectInformation, {"settings": self.settings})
            except Exception:
                pass  # e.g. Project Information borrowed by someone else: the settings just aren't remembered
        self.Close()


def show(uidoc):
    w = UValueWindow(uidoc)
    if w.ok:
        w.ShowDialog()
