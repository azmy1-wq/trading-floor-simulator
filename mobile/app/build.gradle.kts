plugins {
    id("com.android.application")
}

android {
    namespace = "com.tradingfloor.simulator"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.tradingfloor.simulator"
        minSdk = 26
        targetSdk = 36
        // Android only installs an update whose code is higher.
        versionCode = 1
        versionName = "1.0"
        // The address of the site: ./gradlew assembleRelease -PappUrl=https://...
        // Without it, the application asks for the address when it starts.
        buildConfigField("String", "APP_URL", "\"${providers.gradleProperty("appUrl").getOrElse("")}\"")
        manifestPlaceholders["cleartext"] = "false"
    }

    buildFeatures.buildConfig = true

    buildTypes {
        debug {
            // Tests reach a computer that has no certificate.
            manifestPlaceholders["cleartext"] = "true"
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    lint.warningsAsErrors = false
}
