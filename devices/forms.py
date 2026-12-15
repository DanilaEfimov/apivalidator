from django import forms


class TrustRequestForm(forms.Form):
    """

    """
    device_name = forms.CharField(max_length=32, label="Device name", required=True)
    browser_secret = forms.CharField(widget=forms.HiddenInput())
