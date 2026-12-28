#
# SPDX-FileCopyrightText: Paranoid Android
# SPDX-License-Identifier: Apache-2.0
#

# Bootanimation
ifeq ($(strip $(TARGET_BOOT_ANIMATION_RES)),720)
     PRODUCT_COPY_FILES += vendor/aospa/bootanimation/720/bootanimation.zip:$(TARGET_COPY_OUT_PRODUCT)/media/bootanimation.zip
else ifeq ($(strip $(TARGET_BOOT_ANIMATION_RES)),1080)
     PRODUCT_COPY_FILES += vendor/aospa/bootanimation/1080/bootanimation.zip:$(TARGET_COPY_OUT_PRODUCT)/media/bootanimation.zip
else ifeq ($(strip $(TARGET_BOOT_ANIMATION_RES)),1440)
     PRODUCT_COPY_FILES += vendor/aospa/bootanimation/1440/bootanimation.zip:$(TARGET_COPY_OUT_PRODUCT)/media/bootanimation.zip
else
    ifeq ($(strip $(TARGET_BOOT_ANIMATION_RES)),)
        $(warning "TARGET_BOOT_ANIMATION_RES is undefined, assuming 1080p. Set it in aospa_<device>.mk or a makefile inherited before aospa-target.mk, not in BoardConfig.mk")
    else
        $(warning "TARGET_BOOT_ANIMATION_RES must be 720, 1080 or 1440, not '$(TARGET_BOOT_ANIMATION_RES)'. Forcing 1080p")
    endif
    PRODUCT_COPY_FILES += vendor/aospa/bootanimation/1080/bootanimation.zip:$(TARGET_COPY_OUT_PRODUCT)/media/bootanimation.zip
endif
