from django import forms

from .models import BlogComment, ContactMessage


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "message": forms.Textarea(attrs={"rows": 6}),
        }

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("Please enter at least 10 characters.")
        return message


class BlogCommentForm(forms.ModelForm):
    class Meta:
        model = BlogComment
        fields = ["name", "email", "comment"]
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 5}),
        }

    def clean_comment(self):
        comment = self.cleaned_data["comment"].strip()
        if len(comment) < 10:
            raise forms.ValidationError("Please enter at least 10 characters.")
        return comment



class NewsletterSubscriptionForm(forms.Form):
    name = forms.CharField(max_length=120, required=False)
    email = forms.EmailField()

class CertificateVerificationForm(forms.Form):
    credential_id = forms.CharField(
        max_length=120,
    )
