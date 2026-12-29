"""Hand layout of the three north-facing antenna launches and the voice shield.

Dimensions in layout.py coordinates. The rectangular keepouts come from the
ADSBee m1421 §2.2 footprint, mirrored in both axes for U24's 180 degree turn.
"""

from dataclasses import replace

from geometry import GND, Placement, Track

SMA_CENTRES = {"J3": 12, "J4": 32, "J2": 52}
# Round the vendor polygon outwards to whole microns, flush with the edge of the RF pads.
ADSBEE_KEEPOUTS = ((16.65, 28.399, 19.151, 34.245), (16.65, 42.355, 19.151, 45.695))

# Lock each critical conductor and its transitions after routing. Ground
# stitching is included because removing a return can break an RF launch.
CRITICAL = frozenset(
    """
    GND +3V3 +5V 5V_R 3V3_A 3V3_AMP 3V3_R 3V3_CLK 3V3_LNA 3V3_MIX
    MIX_VPOS SW_VDD IFA_BIAS IFA_SUPPLY BUCK_SW BUCK_FB
    ANT ANT2 ANT2_LPF ANT3 BPF1_MID BPF1_OUT LNA_IN LNA_OUT BPF2_IN BPF2_MID
    BPF2_OUT MIX_RF MIX_RF_LC HPF_MID AMP_IN AMP_OUT SPLIT_IN SPLIT_A
    SAW_A ADSB_RF SPLIT_B SAW_B UAT_RF MIX_IF MIX_IF_LC IF1 ATT_IN
    ATT_OUT ATT_THRU ATT_IF XF_IN XF_OUT XF_50 IFA_IN IFA_OUT IFA_PAD
    IF2 IF_HI AMI CLK_LO LO_A LO_B LO_IN XA XB CLK_32K SI_RCLK SCL SDA
    I2S_BCLK SI_BCLK I2S_FS SI_FS SI_DOUT I2S_DIN LOW_GAIN_F
    USB_DP_C USB_DM_C USB_DP USB_DM
    """.split()
)

# Ground at each launch and on either side of the feed. Vias sit outside
# exposed pads. The middle launch retains the original row around J4.
FENCE = (
    *((cx + dx, y) for cx in (12, 52) for dx in (-4.05, -1.4, 1.4, 4.05) for y in (-6, -4.8, -3.6)),
    (7.0, -0.55),
    (8.55, -2.2),
    (9.75, -0.6),
    (11.7, -1.05),
    # Beside FL4, whose own ground pads carry a via each
    (6.2, 6.9),
    (6.9, 13.9),
    (8.5, 12.4),
    (9.15, 13.5),
    (53.45, -1.15),
    (50.95, -1.15),
    (51.55, 0.55),
    (53.9, 0.55),
    (51.75, 2.25),
    (53.9, 2.25),
    (51.75, 4.05),
    (53.9, 4.05),
    (52.05, 6.95),
    (54.15, 6.95),
    (55.65, 8.4),
    (58.3, 6.14),
    (58.3, 8.25),
    (58.3, 11.14),
    (26.0, -3.8),
    (27.95, -1.05),
    (29.55, -1.05),
    (31.1, -3.0),
    # Every 2.4 mm or less beside J4's feed, a tenth of a wavelength at 5.8 GHz
    (30.4, -2.8),
    (28.2, -2.8),
    (24.4, -2.4),
)


# Keep the gap at x=52.835 open for the north feed and x=41 for the LO.
# Skip positions occupied by the mixer, decoupling network and return vias.
SHIELD_VIAS = (
    *((x, 4.85) for x in range(31, 58, 2) if x != 53),
    *((x, 32.83) for x in (31, 33, 35, 43, 45, 49, 51, 53, 55, 57)),
    *((30, 19.84 + 2 * i) for i in range(7)),
    *((58, 23.84 + 2 * i) for i in range(5)),
    (58, 9.84),
    (32.045, 13.005),
)
# Local returns for the aircraft inputs, IF diagonal and LO.
RETURN_VIAS = (
    # Flank J5 shell lands outside the socket keepout and solderable areas.
    (20.8, -5.475),
    (20.8, -2.525),
    (24.2, -5.475),
    (23.35, -1.4),
    # Tie the new ground strip between ANT2 and the U41 enable network to In1.
    (8.95, 7.65),
    (7.28, 0.35),
    (9.12, 0.35),
    (7.25, 4.55),
    (7.05, 5.85),
    (26.4, -1),
    (57.73, 21.29),
    (59.67, 21.29),
    (59.67, 26.75),
    (59.67, 28.57),
    (59.67, 32.21),
    (58.5, 34.24),
    (55.75, 34.19),
    (57.15, 35.59),
    (54.4, 35.54),
    (55.8, 36.94),
    (53.05, 36.89),
    (54.45, 38.29),
    (51.7, 38.24),
    (53.1, 39.64),
    (42.03, 34),
    (39.97, 35.5),
    (39.97, 37),
    (42.03, 37),
    (39.97, 38.5),
)


def apply(placements, tracks, vias):
    """Replace the side launches of the reusable RF blocks at board level."""
    placements = dict(placements)
    for ref, x in SMA_CENTRES.items():
        placements[ref] = Placement(x, -4.9, 90, None)
    placements.update(
        D21=Placement(7.85, -0.55, 180, None),
        D4=Placement(52.35, -1.15, 0, None),
        L1=Placement(53.9275, 8.4, 0, None),
    )

    def retain_via(via):
        net, x, y = via
        if net != GND:
            return True
        return not (
            (x >= 57.9 and y < 12)
            or (x <= 3.8 and 5.95 <= y <= 14.05)
            or (x, y) in {(4.9, 10.7), (53.8, 8.34), (53.8, 7.14), (55.7, 8.54)}
            or (y < -2 and (x <= 13 or x >= 50))
        )

    new_tracks = []
    for t in tracks:
        start = t.points[0]
        if t.net in {"ANT", "ANT2"}:
            continue
        if t.net == GND and start in {
            (5.5, 10.7),
            (58.7, 9.34),
            (58.1, 9.14),
            (54.2, 8.14),
            (54.2, 7.34),
        }:
            continue
        if t.net == "ADSB_RXD" and start == (16.5, 25.0):
            # Keep top copper clear of the module transmission lines.
            t = replace(
                t,
                points=(
                    (16.05, 24.975),
                    (17.85, 24.975),
                    (19.5, 26.625),
                    (19.5, 45.8),
                    (17.6, 47.7),
                    (17.6, 48.7),
                ),
            )
        if t.net == "3V3_R" and start == (43.2, 30.04):
            t = replace(t, points=((43.1, 29.74), (44.98, 29.74), (46.3, 31.06), (46.3, 43.94)))
        if t.net == "LOW_GAIN_F" and start == (54.7, 43.84):
            # Same south gap as the supply, away from the LO entry.
            t = replace(
                t, points=((44.2, 23.44), (44.2, 26.6), (47.3, 29.7), (47.3, 36.44), (54.7, 43.84))
            )
        new_tracks.append(t)
    new_tracks.extend(
        (
            Track(
                "ANT2",
                (
                    *((12, -4.9), (12, -2.65), (10.95, -1.6), (9.25, -1.6), (8.2, -0.55)),
                    *((8.2, 5.95), (7, 7.15), (7, 8.275)),  # ends clear of FL4's pad
                ),
            ),
            Track("ANT2_LPF", ((7, 11.525), (7, 12.8), (8.2, 14), (8.2, 14.225))),
            Track(
                "ANT",
                (
                    (52, -4.9),
                    (52, -0.5),
                    (52.835, 0.335),
                    (52.835, 7.0),
                    (53.14, 7.305),
                    (53.14, 10),
                ),
            ),
            Track("ANT", ((53.14, 10), (53.895, 10), (54.6, 10.705))),
            Track(GND, ((7.5, -0.55), (7.0, -0.55)), 0.3),
            Track(GND, ((52.7, -1.15), (53.45, -1.15)), 0.3),
            Track(GND, ((54.715, 8.4), (55.65, 8.4)), 0.3),
        )
    )
    new_vias = tuple(filter(retain_via, vias)) + tuple(
        (GND, x, y) for x, y in FENCE + SHIELD_VIAS + RETURN_VIAS
    )
    return placements, tuple(new_tracks), new_vias
