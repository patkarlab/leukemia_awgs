FROM localhost/leukemia_awgs/from_pharmcat:1
USER 0:0
# awgs_sv: its packages stand in assets/software/awgs_sv.packages.tsv
COPY ["/home/hemat/anaconda3/envs/awgs_sv", "/home/hemat/anaconda3/envs/awgs_sv/"]
COPY --from=made --chmod=0755 tool /opt/leukemia_awgs/tool
ENTRYPOINT []
ENV CONDA_DEFAULT_ENV="awgs_sv"
ENV CONDA_PREFIX="/home/hemat/anaconda3/envs/awgs_sv"
ENV GSETTINGS_SCHEMA_DIR="/home/hemat/anaconda3/envs/awgs_sv/share/glib-2.0/schemas"
ENV HOME="/root"
ENV LANG="C.UTF-8"
ENV LC_ALL="C.UTF-8"
ENV PATH="/home/hemat/anaconda3/envs/awgs_sv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ENV XML_CATALOG_FILES="file:///home/hemat/anaconda3/envs/awgs_sv/etc/xml/catalog file:///etc/xml/catalog"
CMD ["/bin/bash"]
