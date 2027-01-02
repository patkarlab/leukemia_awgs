FROM localhost/leukemia_awgs/base:1
USER 0:0
# decon: its packages stand in assets/software/decon.packages.tsv
COPY ["/home/hemat/anaconda3/envs/decon", "/home/hemat/anaconda3/envs/decon/"]
ENV CONDA_DEFAULT_ENV="decon"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/decon"
ENV GSETTINGS_SCHEMA_DIR="/home/hemat/anaconda3/envs/decon/share/glib-2.0/schemas"
ENV PATH="/home/hemat/anaconda3/envs/decon/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ENV RSTUDIO_WHICH_R="/home/hemat/anaconda3/envs/decon/bin/R"
CMD ["/bin/bash"]
