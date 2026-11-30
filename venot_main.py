"""Lance le bot Afree sur le téléphone « usb » de config.TELEPHONES."""

from main import choisir_telephone, lancer

if __name__ == "__main__":
    device_id, options = choisir_telephone("usb")
    lancer(device_id, **options)
