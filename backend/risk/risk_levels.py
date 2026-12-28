RISK_DATABASE = {
    "camera": {
        "level": "High",
        "title": "Camera Access",
        "message": "The application may access your camera.",
        "recommendation": "Allow only if required.",
        "evidence": "Camera access permission requested."
    },

    "microphone": {
        "level": "High",
        "title": "Microphone Access",
        "message": "The application may access your microphone.",
        "recommendation": "Allow only if voice communication is needed.",
        "evidence": "Microphone access permission requested."
    },

    "location": {
        "level": "High",
        "title": "Location Access",
        "message": "The application may collect your location.",
        "recommendation": "Verify whether location is necessary.",
        "evidence": "Location access permission requested."
    },

    "cookies": {
        "level": "Low",
        "title": "Cookies",
        "message": "Cookies may be used for personalization or analytics.",
        "recommendation": "Review your cookie preferences.",
        "evidence": "Cookies detected in the application."
    },

    "contacts": {
        "level": "High",
        "title": "Contacts Access",
        "message": "The application may access your contacts.",
        "recommendation": "Allow only if you want to find or invite friends.",
        "evidence": None
    },

    "photos": {
        "level": "Medium",
        "title": "Photos Access",
        "message": "The application may access your photos or images.",
        "recommendation": "Share selected photos instead of your full library.",
        "evidence": None
    },

    "storage": {
        "level": "Medium",
        "title": "File and Storage Access",
        "message": "The application may access files you store or upload.",
        "recommendation": "Avoid uploading sensitive files.",
        "evidence": None
    },

    "clipboard": {
        "level": "High",
        "title": "Clipboard Access",
        "message": "The application may read text you copy or paste.",
        "recommendation": "Avoid copying passwords while using the app.",
        "evidence": None
    },

    "analytics": {
        "level": "Low",
        "title": "Usage Analytics",
        "message": "The application may track how you use it.",
        "recommendation": "Turn off analytics in settings if possible.",
        "evidence": None
    },

    "device_information": {
        "level": "Low",
        "title": "Device Information",
        "message": "The application may collect device, browser or IP details.",
        "recommendation": "Check how long this data is kept.",
        "evidence": None
    },

    "payment_information": {
        "level": "Medium",
        "title": "Payment Information",
        "message": "The application may process your payment details.",
        "recommendation": "Check who handles payments and whether cards are stored.",
        "evidence": None
    },

    "third_party_sharing": {
        "level": "High",
        "title": "Third-Party Sharing",
        "message": "Your data may be shared with other companies.",
        "recommendation": "Look for an opt-out before accepting.",
        "evidence": None
    },
}
